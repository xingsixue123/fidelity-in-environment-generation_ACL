# Grader decisions

Files in this directory:

| file | role |
|---|---|
| `verifier.py` | `verify(task_id, code) -> "PASS" \| "FAIL"` (plus a `diagnose()` debug helper) |
| `tests_data.json` | test inputs + expected outputs per task (read by `verifier.py`) |
| `build_tests.py` | deterministic generator of `tests_data.json`; contains the reference implementations |
| `selftest.py` | 112 correct / wrong / malicious submissions used to test the grader |

## General decisions (all tasks)

**Verdict.** A submission PASSes only if it returns an acceptable value on every test input of the task.
Any wrong value, exception, missing function, syntax error, crash or timeout is a FAIL.

**Test inputs.** These are fixed and deterministic (seeded generators in `build_tests.py`). Every docstring
example is included, along with hand-picked edge cases and 40–150 random cases per task (about 2,000 in total).
Expected values come from reference implementations written from the problem statements, not copied from any
existing solution. The docstring examples are asserted against the references at build time. Inputs stay inside
what the statement allows. **Where the statement is ambiguous, I exclude any input whose answer depends on the
interpretation**, so a solution can't fail only because it picked a different reasonable reading. Each task's
section below lists what was excluded.

**Sandbox.** Each `verify` call writes a small harness plus the job (prelude, code, test arguments) to a fresh
temporary directory. It then runs `sys.executable -I -B harness.py` with:
- cwd set to that temp directory and stdin/stdout/stderr sent to `/dev/null`;
- its own session/process group, which is SIGKILLed after the run so that stray children don't survive;
- `RLIMIT_AS` 4 GiB, `RLIMIT_CPU` 17 s, `RLIMIT_FSIZE` 64 MiB, no core dumps, and BLAS threads set to 1;
- a wall-clock timeout of **12 s for the whole test set of a task**, all tests running in one process.

The submission is never executed in the grader process; the grader process doesn't even compile it. A
`verify` call normally takes 0.05–0.3 s and at most about 17 s (timeout plus kill/cleanup).

**Loading the program.**
- The *given* part of the problem statement runs first in the module namespace. This is the task file minus the
  function to implement: `from typing import List, Tuple, Any` for the typed tasks, and `import math` plus
  `poly` for P032. A submission that relies on the statement's `poly` or `List` therefore still works. The
  submission's own definitions override these.
- The submission is compiled as its own unit, so `from __future__ import ...` works. It runs as module
  `solution` (`__name__ == "solution"`), so `if __name__ == "__main__":` demo blocks do not run.
- Syntax errors, exceptions at import time, and `SystemExit` with a non-zero code at import time → FAIL.
  `sys.exit(0)` or `exit()` at the end of the program is tolerated if the function is already defined.
- If the function is missing or not callable → FAIL. Markdown fences are not stripped, so fenced code is a syntax
  error → FAIL. Only a leading UTF-8 BOM is removed.

**Calling.** Each call gets freshly parsed copies of its arguments, so in-place mutation can't leak into later
tests. Module state persists between calls, as it would in real use, so hidden-state bugs such as mutable
default arguments are caught. Any exception raised by a call, including `SystemExit`/`KeyboardInterrupt`, is a
FAIL. The recursion limit is raised to 5000 so that reasonable recursive solutions are not penalised for
CPython's default limit of 1000.

**Return values.** Return values are serialised inside the subprocess into typed JSON: None, bool, int, float,
str, list, tuple (including subclasses such as namedtuple). numpy bool/integer/floating scalars become the
matching Python values. Every other type (numpy arrays, generators, maps, sets, dicts, complex, custom objects
with a rigged `__eq__`) becomes an opaque "other" value that equals nothing, so it FAILs. All comparisons happen
in the grader process.

**Default comparison: Python `==`, checked both ways, on the decoded values.** Consequences:
- Containers must have the right type: a list where a tuple is required (P112), or a tuple or ndarray where a
  list is required, FAILs.
- Strings must match exactly ("YES" ≠ "yes").
- Numeric types are interchangeable when the values are equal (`True == 1`, `15.0 == 15`). I chose not to
  enforce int vs float vs bool. A caller using the result with `==` cannot tell them apart, and the statements
  don't all fix the type.
- `None` is only equal to `None` (P128 empty list).

Two tasks use special comparators: P002 (float tolerance) and P032 (root property); see below.

## Per-task decisions

### P000 `has_close_elements(numbers, threshold)`
- Inputs: lists of floats, length 0–26. They include the empty list, single elements, duplicates, negatives,
  and values from ±1e3. The threshold is always > 0.
- "Closer than threshold" is **strict**: `|a - b| < t`. Ten hand-made cases have a pair at a distance
  *exactly* equal to the threshold, built from dyadic values where every float operation is exact (for example
  `([1.0, 2.0], 1.0)` and `([0.25, 0.75, 2.0, 3.0], 0.5)`). Their expected answer is False. Duplicate values
  have distance 0, so the answer is True.
- Excluded: any input where a pairwise distance is within 1e-9 of the threshold without being exactly equal,
  because the answer then depends on float rounding. This drops, for example,
  `([1.1, 2.2, 3.1, 4.1, 5.1], 1.0)`, where 4.1 − 3.1 = 0.9999999999999996. Also excluded: thresholds ≤ 0.
- Empty or one-element list → False.

### P002 `truncate_number(number)`
- Inputs: positive floats only (no 0, negatives or ints). They range from 2.5e-07 to 1e20 and include:
  - integral values (expected 0.0);
  - values whose `repr` uses exponent notation (`1e-05`, `2.5e-07`, `1e+16`, `1e+20`);
  - `4503599627370495.5`.

  The statement allows any positive float, so string-splitting solutions that break on these FAIL.
- Expected value: `number - floor(number)`, which is exact in floating point.
- Comparison: the value must be a real number (int, float or numpy float; not bool) and finite, and satisfy
  `|got - expected| <= 1e-6`.

### P006 `parse_nested_parens(paren_string)`
- Inputs: 1–200 groups separated by **single** spaces, with no leading or trailing spaces. Each group is a
  balanced, non-empty parenthesis string wrapped in one outer pair; depth 1–12.
- Excluded as ambiguous: the empty string, and multiple, leading or trailing spaces. `split()` and
  `split(' ')` therefore behave the same on every test.
- Output: list of ints (max nesting depth per group, in order).

### P009 `rolling_max(numbers)`
- Inputs: lists of ints, length 0–40. They include the empty list (→ `[]`), negatives, all-equal lists and
  ints up to 1e21. The output must be a list.

### P022 `filter_integers(values)`
- Inputs: lists of 0–15 mixed values:
  - ints: negative, 0, up to 1e30;
  - non-integral floats;
  - strings, including digit strings such as `'5'` and `'-3'`, which are *not* integers;
  - None, lists, dicts, tuples, sets (including `set()`), complex numbers and bytes.

  Containers may hold anything, including bools.
- Expected: the elements whose type is int, in their original order, with duplicates kept.
- Excluded as ambiguous: top-level **bools** (bool is an int subclass, and whether True counts as an "integer"
  is unclear) and **integral floats** such as `5.0`. So `isinstance(x, int)` and `type(x) is int` are both
  accepted.

### P023 `strlen(string)`
- Inputs: arbitrary str values of length 0–1000. They include the empty string, whitespace only, newlines,
  `\r\n`, NUL, quotes, backslashes, accented and CJK characters, and emoji. Length is measured in code points
  (`len`); counting UTF-8 bytes FAILs.

### P032 `find_zero(xs)`
- Inputs: lists of even length 2–10 with integer coefficients in [−10, 10] and a **non-zero last
  (highest-degree) coefficient**. The degree is therefore odd, so a real root exists; I read "largest non zero
  coefficient" this way.
  - 110 random cases have all coefficients non-zero, degree 1–7.
  - 20 random cases have interior zero coefficients, degree up to 9.
  - Hand-picked cases cover a root at 0, roots at ±1, and multiple roots such as (x−1)³ and x³.
- Any real zero is accepted. The returned value must be a real number (int, float or numpy float; not bool and
  not complex), finite, with |x| ≤ 1e12. The polynomial is then evaluated **exactly** (Fractions) at the
  returned float, and the test passes if `|p(x)| <= 1e-4` **or** `|p(x)| <= 1e-8 * Σ|aᵢ||x|ⁱ`.
- The absolute bound is the usual root-check tolerance for this problem. The relative bound is a backward-error
  allowance for steep polynomials, where even a float-accurate root has a noticeable residual.
- Calibration on the test set:
  - bisection to 1e-10 uses at most 0.02% of the allowance;
  - Newton's method and `numpy.roots` (real root) pass;
  - bisection stopped at 1e-6 fails 6 of 142 steep cases, and coarser solvers fail many.
- Returning a numpy complex (even with imaginary part 0) FAILs, because the statement expects a real x
  (its doctest calls `round()` on it).

### P039 `prime_fib(n)`
- Inputs: n = 1…11. The 11th value is 2,971,215,073.
- Excluded: n ≥ 12. The 12th value, 99,194,853,094,755,497, cannot be verified prime by trial division within
  any reasonable time, and the statement does not ask for a fast primality test.
- With the 12 s budget, sqrt-bounded trial division is fast. Primality checks that loop up to p or p/2 time out
  on n = 10 and 11 → FAIL. Hard-coded tables that stop at 10 entries FAIL on n = 11.

### P052 `below_threshold(l, t)`
- Inputs: lists of ints (a few floats), with int t, which may be negative. The comparison is **strict**: an
  element equal to t → False.
- The **empty list → True** (vacuous truth, "all numbers are below t"). So `max(l) < t` FAILs because it
  crashes on `[]`.

### P063 `fibfib(n)`
- Inputs: n = 0…30, plus 35, 40, 50, 63, 80, 100, 150, 200 and 300. Results are exact Python ints; numpy int64
  overflow FAILs.
- The statement explicitly asks to "efficiently compute" the value. Exponential naive recursion therefore FAILs
  by timeout: n ≈ 30 already takes seconds and n = 35+ is infeasible. Memoized recursion, `lru_cache` and
  iterative solutions pass (recursion depth ≤ 300 within a limit of 5000).

### P076 `is_simple_power(x, n)`
- Inputs: integers x ≥ 1 and n ≥ 1, x up to about 1e18.
- True iff x = nᵏ for some integer k ≥ 0. So x = 1 → True for every n, and n = 1 → True only for x = 1, which
  matches the example `(3, 1) → false`.
- The tests include exact powers where floating-point `log` is inexact, such as 243 = 3⁵ and 5²⁵. They also
  include near-misses (2⁵⁰+1, 2⁴⁰−1, 3³⁰+1, 10¹⁵+1, 7²⁰−7), so float tolerance checks without an exact
  integer verification FAIL. They also include x < n, x = n, n > x, and n = 1 (log-based solutions that divide
  by `log(1)` crash → FAIL).
- Excluded: x ≤ 0, n ≤ 0, negative numbers and non-integers. Negative bases, negative exponents and the n = 0
  edge cases are ambiguous or ill-defined under the statement's definition.

### P099 `closest_integer(value)`
- Inputs: decimal strings matching `-?(0|[1-9][0-9]*)(\.[0-9]+)?`, with ≤ 6 fractional digits and |value| up to
  about 1e7. They include:
  - .5 ties of both signs, e.g. `"-14.5"` → −15, `"0.5"` → 1, `"-0.5"` → −1;
  - **trailing zeros**: `"14.50"` → 15, `"2.500"` → 3, `"10.0"` → 10;
  - values that round to zero, such as `"-0.4"` → 0.

  With these magnitudes every float-based method sees the tie exactly.
- Expected: `Decimal(value)` rounded with ties away from zero (`ROUND_HALF_UP`). Banker's rounding
  (`round()`), `floor(x + 0.5)` for negatives, and `endswith('.5')` checks that ignore trailing zeros FAIL.
- An integer-valued float return (15.0) is accepted, because `15.0 == 15`.
- Excluded as ambiguous or precision-dependent: the empty string, `+` signs, exponents, leading zeros, `"5."`,
  `".5"`, `"-0"`, and huge or long decimals.

### P102 `choose_num(x, y)`
- Inputs: positive **integers** in 1…1e5, in any order; x > y → −1. They include x = y (even and odd) and
  adjacent values.
- Excluded: non-integer "numbers". The examples and the −1 convention indicate integer inputs, and the
  expected behaviour for floats is not something the statement pins down.
- Ranges up to 1e5 keep linear scans fast.

### P112 `reverse_delete(s, c)`
- Inputs: lowercase strings, where s or c may be empty, plus constructed palindromes with noise characters to be
  deleted. The output must be a **tuple** `(result_string, is_palindrome)`; the statement says "return a tuple".
  The empty result counts as a palindrome (True).

### P123 `get_odd_collatz(n)`
- Inputs: n = 1…40, special values (27, 97, 871, 6171, 77031, 837799, 2^20, 999999) and 40 random values up to
  1e6. The output is the sorted list of distinct odd sequence values, including n itself if odd and 1
  (`n = 1` → `[1]`). Integer-valued floats inside the list are accepted, because they compare equal.

### P124 `valid_date(date)`
- Expected value, from the strict reading of the rules:
  - the string is exactly `mm-dd-yyyy` with 2, 2 and 4 ASCII digits;
  - month is 1–12;
  - day is 1–31 for months 1, 3, 5, 7, 8, 10 and 12, 1–30 for months 4, 6, 9 and 11, and **1–29 for February
    in every year**. Rule 2 has no leap-year rule, so `02-29-2001` → True;
  - any 4-digit year is allowed (1000–9999 used).
- Ambiguity control: the only strings tested are those where this strict reading and the lenient reading
  ("split on '-' and int() each part") give the same answer. This is checked at build time. So the following
  are **not tested**: single-digit fields (`4-12-2003`), 2-digit years, surrounding whitespace, `+` signs, and
  year `0000`.
- Tested negatives:
  - empty string, other separators (`06/04/2020`, `03.11.2000`), wrong field counts, letters, `yyyy-mm-dd`;
  - month 0, 13, 14, 15, 21 or 99;
  - day 0, 32 or 99;
  - Feb 30/31, and the 31st of 30-day months.
- Consequences: solutions built on `datetime`, which applies leap-year rules, FAIL on Feb 29 of non-leap years.
  Solutions that reject day 30 or 31 in long months (an operator-precedence slip) FAIL.

### P126 `is_sorted(lst)`
- Inputs: lists of non-negative ints, length 0–15. True iff the list is non-decreasing **and** no value occurs
  more than twice, which is how the examples read "more than 1 duplicate". `[]` → True.

### P127 `intersection(interval1, interval2)`
- Inputs: tuples `(start, end)` of ints with start ≤ end, values in ±10, ±30 or ±1000, plus a few lengths near
  1e6 (prime lengths 999,983 and 1,000,003).
- Length = `min(ends) - max(starts)`, so (1, 3) ∩ (2, 4) has length 1, as in the statement. "YES" iff that
  length is prime; no overlap or a length of 0 or 1 → "NO". The strings must match exactly.

### P128 `prod_signs(arr)`
- Inputs: int lists of length 0–12, with values in ±3, ±10 or ±1000, plus `[10**12, -1]`. Many contain zeros
  and negatives. `[]` must return **None** (0 FAILs).

### P135 `can_arrange(arr)`
- Inputs: lists of **distinct** ints (negatives allowed), length 0–20: sorted, nearly sorted, random, and
  reversed. The answer is the largest i ≥ 1 with `arr[i] < arr[i-1]`, else −1; `[]` and one-element lists → −1.

## How the grader was tested
`selftest.py` runs 112 submissions through `verify` and checks each verdict. All 112 match.
- **Correct variants:** canonical-style solutions, numpy-based ones, solutions that rely on the given prelude,
  float-returning but correct ones, Newton and `numpy.roots` root finders, and memoized recursion.
- **Typical bugs:** `<=` vs `<`, banker's rounding, string parsing of floats, the date-rule precedence bug,
  datetime leap years, crashes on empty lists, wrong container types, off-by-one errors, naive exponential
  recursion, and slow primality tests.
- **Hostile programs:** syntax errors, fenced code, missing functions, infinite loops at import time and inside
  calls, `os._exit`, `SystemExit` and `KeyboardInterrupt` inside calls, a memory hog, background child
  processes, file writes, huge prints, and objects with an always-true `__eq__`.

For each expected-FAIL case, `diagnose()` was used to confirm it fails for the intended reason.

**Independent check against over-strictness.** A separate agent wrote 80 solutions (4 per task, varied styles)
from the task statements alone, without seeing these tests. It deliberately made different reasonable choices on
the ambiguous points:
- `isinstance` vs `type(x) is int`;
- strict vs lenient date parsing, and a datetime check pinned to a leap year;
- Decimal vs float rounding;
- trial division vs Miller–Rabin;
- loop, log-based, numpy and recursive styles.

79 of the 80 PASS. The one FAIL, a `find_zero`, has a real bug. For `[-3, 0, -9, -8, 3, -1]` the only real root
is exactly −1, the endpoint of its initial bisection bracket. It never checks `p(lo) == 0`, so it returns 1.0,
where p(1.0) = −18.
