# DECISIONS – hidden grader for batch_1

Deliverable: `verifier.py` (`verify(task_id, code) -> "PASS" | "FAIL"`). No data files are needed: reference
implementations and the (deterministic, seeded) test inputs are generated inside `verifier.py`.
`selftest/` holds my own tests of the grader and is not needed at grading time: `run_selftest.py` (≈2–7 correct
and wrong programs per task: `solutions.py`), `more_good.py` (extra correct variants), `robustness.py` (hostile
submissions: infinite loops, `os._exit`, memory/file bombs, ...), `crosscheck.py` (reference implementations vs
independent alternatives and the statements' examples), `explain.py` (prints why a program failed).

## How a submission is judged (all tasks)

* Each task has a reference implementation written from the problem statement, and a fixed list of inputs
  (statement examples, hand-picked edge cases, exhaustive small cases where cheap, seeded random cases).
  Between 24 (P023) and ~2350 (P127) calls per task.
* The submission runs in a **separate interpreter** (`sys.executable -I`, own temp dir, own process group,
  stdin/stdout/stderr detached, `RLIMIT_AS` 4 GiB, `RLIMIT_CPU` 40 s, `RLIMIT_FSIZE` 32 MiB). The child only
  receives the *inputs*; it returns a type-tagged JSON copy of every result; expected values and comparison stay in
  the parent. The submission is loaded with `__name__ == "submission"` so `if __name__ == "__main__":` blocks do not
  run. Output printed by the submission is discarded.
* Limits: 6 s per call (SIGALRM) and 20 s for the whole run, then the process group is killed; a typical verdict
  takes 0.05–0.3 s, worst case (a submission that swallows the alarm) ≈ 20 s. The first exception/timeout in a call
  aborts the run (verdict FAIL anyway).
* **FAIL** on: syntax error, exception at import, missing/non-callable function, exception in any call
  (including RecursionError, wrong arity), timeout, crash/`sys.exit`/`os._exit`, any wrong value, any wrong
  *type* of value. `verify` never raises (unknown task id, non-str code -> FAIL).
* **Names from the statement are available.** The imports in the statement (`from typing import List, ...`,
  `import math`) and, for P032, the statement's own `poly` are pre-defined in the submission's namespace before
  its code runs. A submission that omits them (but uses them) is therefore not penalised; a submission that
  defines its own overrides them. The function under test must be defined by the submission itself.
* **Strict types.** Values are compared with `==` *and* identical type: `True` is not `1`, `2.0` is not `2`,
  a tuple is not a list, a generator/ndarray/dict/other object is wrong. Exceptions: numpy scalars
  (`np.int64`, `np.bool_`, `np.float64`, ...) are converted to the equivalent Python scalar first (numpy is
  allowed in the grading environment); numpy *arrays* are not accepted where a list is required.
  Boolean-returning tasks (P000, P052, P076, P124, P126) must return a real `bool`; "YES"/"NO" (P127) is
  case sensitive.
* The submission may mutate its arguments (each call gets a fresh copy). It may be stateful (memoisation,
  globals) – cases are deliberately run in a mixed order for P039.
* Code is taken literally: no stripping of markdown fences, no extraction of code from prose.
* Inputs outside the statement (negative numbers where "positive" is stated, malformed strings, …) are not tested
  unless the statement defines the result. Where the statement is ambiguous I **do not test** the ambiguous
  input (so both readings PASS) – see per-task notes.

## Per task

**P000 has_close_elements.** "Closer than threshold" is strict: pair is close iff `|a-b| < threshold`.
Boundary cases with exactly representable values (`[0.0, 1.0], 1.0` -> False). Duplicates with threshold `0.0`
-> False (distance 0 is not < 0). Empty / one element -> False. ints and floats, negatives, unsorted input where
the close pair is not adjacent in input order, 2000-element lists (no early exit). Threshold is never negative.
Result must be a `bool`.

**P002 truncate_number.** Inputs: positive floats up to about 1e6 (smallest ~1e-5). Expected `x - floor(x)`; accepted if the result is
an int/float within 1e-9 of it (so `x % 1`, `x - int(x)`, `modf`, Decimal are fine; `round(frac, 2/3)`, the integer
part, string-splitting that loses digits are not). Magnitudes are capped at 1e6 so that "fractional part of the
float" and "fractional part of the printed decimal" agree to < 1e-9.

**P006 parse_nested_parens.** Well-formed groups only. Groups are the non-empty space-separated tokens, so `""`,
`"   "` -> `[]`, and leading/trailing/multiple spaces do not create groups (a `split(' ')` without filtering that
yields `0` for empty tokens FAILs). Depth up to 300 (recursion limit 1000 untouched), up to 500 groups.
Must return a `list` of `int`.

**P009 rolling_max.** Lists of ints (negatives, empty, huge ints, 2000 elements). Must be a `list` (a tuple,
generator or ndarray fails).

**P022 filter_integers.** "Integer" = value of type `int`. Floats with integral value (`2.0`), digit strings,
`None`, containers, complex, bytes, nan/inf are not integers. **`bool` values are never used as inputs**:
`isinstance(True, int)` makes the statement ambiguous, so both `isinstance(x, int)` and "exclude bools"
solutions pass. Output order and duplicates preserved; result is a list.

**P023 strlen.** `len(string)` in code points (so `'😀'` is 1, `'日本語'` is 3; a UTF-8 byte count FAILs). Includes
empty string, NUL, newlines, a 10^6-character string. Result must be an `int`.

**P032 find_zero.** Inputs: even number of coefficients (degree 1, 3, 5, 7), **last (highest-degree) coefficient
non-zero** (my reading of "largest non zero coefficient"; no trailing zeros are tested), all real root
magnitudes ≤ 1e5. Mix: the two doctest polynomials, root 0, large/small/steep cases (root 1e5, `x^3 - 1e9`),
80 random polys in the HumanEval style (coefficients in [-10,10], 2·k coefficients, k=1..4) and 25 more.
Accepted answer = any finite int/float `x` such that **either** `|poly(xs, x)| < 1e-4` (the usual
HumanEval criterion, evaluated with the statement's `poly`) **or** an exact (Fraction) sign change shows a true
root within `1e-6·max(1,|x|)` of `x` – the second clause exists because the canonical 1e-10 bisection leaves a
residual of 1.7e-4 on the steep cubic with root 1000. Any root may be returned; the doctest rounding to 2 decimals
is therefore satisfied by construction. Roots ≥ 5e5 are not tested because the textbook `while end-begin > 1e-10`
bisection cannot terminate there (float spacing > 1e-10).

**P039 prime_fib.** n = 1..11 (2 … 2971215073), each also in shuffled order and repeated calls. n ≥ 12 is not
tested: F(83) = 99194853094755497 needs a real primality test, trial division to √ is ~3·10^8 steps – the statement
gives no bound and gives no hint of big-number arithmetic. Consequence: a program that hard-codes the first 11
values passes; one that uses O(x) trial division (no √ bound) times out at n = 10 and FAILs. Must return `int`.

**P052 below_threshold.** "Below" is strict (`<`); empty list -> True; ints and floats, negatives, 5000-element lists.
Must return a `bool` (not `int`, not a truthy value).

**P063 fibfib.** n ≥ 0 only (negative n is undefined). The statement asks for an **efficient** computation, so
tests include n = 25, 40, 41, 50, 64, 100, 150, 200, 300: the naive triple recursion cannot finish n = 40 (6 s
per-call limit) -> FAIL, whereas iterative, memoised (depth 300 stays under Python's recursion limit),
matrix-power solutions pass. Exact big-int results required (float arithmetic FAILs). Must return `int`.

**P076 is_simple_power.** Valid inputs: integer `x ≥ 0`, integer `n ≥ 1`. `x = n**k` for an integer `k ≥ 0`:
`(1, n)` -> True for every n (doctest `(1,4)`), `(x, 1)` -> True only for `x == 1`, `(0, n)` -> False.
`n ≤ 0`, negative `x`, and floats are not tested (ambiguous: `(-8,-2)`, `0**0`, …). Large exact cases
(`3**100`, `2**64±1`, `10**18`, `7**20`) catch float/`math.log` solutions. Must return `bool`.

**P099 closest_integer.** Input is a decimal string with optional sign and optional fractional part, at most 5
fractional digits (never within 1e-6 of a half unless it is an exact half), |value| < 1e12 (so `float(value)` is
exact enough and Decimal/string/float solutions agree);
no exponents, `+`, whitespace, leading `.`/trailing `.`. Reference: exact `Decimal` `ROUND_HALF_UP`
(= half away from zero). Halves incl. trailing zeros (`"14.50"`), negatives, `"-0.4"` -> `0`. Banker's rounding,
`floor(x+.5)` on negatives, truncation FAIL. Float-artifact inputs such as `"0.49999999999999994"` are **not**
tested. Must return an `int` (not float).

**P102 choose_num.** Positive integers only (`x,y ≥ 1`; floats/zero/negatives untested – the canonical
`y % 2` logic is meaningless for them). `x > y` -> -1, single odd value -> -1, ranges up to 10^7 (linear scans
still pass). Exhaustive for 1 ≤ x,y ≤ 30. Must return `int`.

**P112 reverse_delete.** Case-sensitive, character-wise deletion (`c` is a *set of characters*, not a substring);
empty `s`/`c`, everything deleted (`('', True)`), spaces/digits kept as ordinary characters. Result must be a
**tuple** `(str, bool)` exactly (the statement says tuple and shows `('bcd',False)`); a list FAILs.

**P123 get_odd_collatz.** n ≥ 1 up to 10^6 (≤ 524 steps, so one-frame-per-step recursion works). The sequence stops
at 1 (1 is included, `n=1 -> [1]`). Strictly increasing list of ints (a `list`, sorted, no duplicates).

**P124 valid_date.** Implemented exactly as written: format `mm-dd-yyyy` (2 digits, 2 digits, 4 digits, ASCII
digits, `-` separators), month 1–12, day 1–30/31, **February 1–29 in every year** (no leap-year logic – a
`datetime`-based solution FAILs on `02-29-2001`). Tested: the full grid month 00–13 × day 00–32, February in
several years, wrong separators, extra/missing fields, letters, empty string, reordered fields. **Not tested
(ambiguous):** 1-digit month/day, 2-/5-digit years, surrounding whitespace, non-ASCII digits. Must return `bool`
(`None` for empty string FAILs), must not raise on malformed strings.

**P126 is_sorted.** Non-negative ints. True iff non-decreasing **and** no value occurs 3 or more times (the
examples: two copies are fine, three are not). `[]` and singletons -> True (vacuously sorted). Exhaustive over
all lists of length ≤ 5 on {0,1,2,3}, plus longer/random/2000-element lists. Must return `bool`.

**P127 intersection.** Intervals are tuples of ints (negatives allowed), start ≤ end. Length = `min(end) - max(start)`
(not the number of integer points). "YES" iff length is prime (so 0, 1, negative = no intersection -> "NO").
Exhaustive over all interval pairs in [-4,4], plus random pairs with intersection lengths up to ~10^6 including
primes such as 999983 and 1000003. Exact strings "YES"/"NO".

**P128 prod_signs.** Integer arrays (zeros, negatives, up to 10^12 magnitude, 1000 elements); empty -> `None`
(`0` for empty FAILs). Result: `sign_product * sum(|a|)`; must be an `int`. Exhaustive over all arrays of length ≤ 4
over {-2..2}.

**P135 can_arrange.** Arrays of distinct numbers (the statement guarantees no duplicates). Largest index `i ≥ 1`
with `arr[i] < arr[i-1]`; index 0 has no predecessor and is never returned; empty/one element -> -1.
Exhaustive over all permutations of length ≤ 6, plus random and 2000-element arrays. Must return `int`.

## Judgement calls worth knowing about

1. Efficiency is enforced only where the statement asks for it (P063). P039's missing bound is handled by capping n
   at 11; P102/P127 etc. are not penalised for linear algorithms within the tested ranges.
2. Ambiguous inputs are left out of the tests rather than guessed (P022 bools, P124 loose formats, P076 n ≤ 0,
   P099 huge/precision-edge strings, P102 floats).
3. Statement-literal behaviour wins over "typical" implementations: February always has 29 days (P124), strict `<`
   (P000, P052), duplicates limit is "no value 3+ times" (P126), delete characters not substrings (P112).
4. Return types are checked strictly (bool/int/str/tuple/list), because the statements specify them (signatures,
   examples) and a loose truthiness/`==` check would accept `1` for `True` or `[...]` for a tuple.
5. Local verification was done with Python 3.10 without numpy (that is what this machine has); the code uses only
   the standard library and works unchanged on 3.12. The numpy-scalar normalisation path was checked with a stub
   module; `selftest/solutions.py::GOOD_NUMPY` holds numpy-based correct programs that are run only if numpy is
   importable.
