# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. It needs no data files: the test
inputs are generated in `verifier.py` from fixed seeds, and the expected outputs come from trusted
reference implementations that also live in `verifier.py`. For debugging, run
`python verifier.py P076 solution.py`, which prints the verdict and the first failing test.

## General rules (all tasks)

**Execution / sandbox**
- Each `verify` call starts one child process with `sys.executable -B -P -c <runner> <payload>`. `-P`
  is only passed on Python 3.11 and later. The child runs in a fresh temp directory with stdin closed.
  The child's stdout and stderr are redirected to `/dev/null` before the submission is loaded, so
  prints do no harm. The child also gets an address-space limit (`RLIMIT_AS` = 4 GiB), a CPU limit
  (timeout + 5 s), a 16 MiB file-size limit, and single-threaded BLAS env vars. It runs in its own
  session, and on timeout the whole process group is killed.
- The submission is exec'd as a module named `solution`, **not** `__main__`. Code under
  `if __name__ == "__main__":` (input(), doctest runs, demos) does not run. Module-level code does run:
  an exception at import → FAIL. A module-level `sys.exit()` is tolerated if the function was already
  defined.
- **Stub preamble is pre-loaded.** Before the submission runs, the module namespace receives the
  module-level code of the task stub. For P000/P006/P009/P022 this is the `typing` imports. For P032
  it is `import math` plus the given `poly()` helper. The submission can redefine any of these.
  Reason: the problem statement provides this code, so a submission that relies on `List` or `poly`
  without repeating them is still a correct implementation of the asked function. This leniency only
  affects programs that would otherwise die with a `NameError`.
- The child only *calls* the function on every test input. Each call gets a deep copy of the
  arguments, so in-place mutation of inputs is allowed and harmless. For each call the child sends back
  a type-tagged encoding of the return value, or the exception name. The parent does all the comparing.
  The result line is written to a private dup of the original stdout and prefixed by a random nonce,
  so a submission cannot fake it by printing.
- **Time limit:** one wall-clock limit of **10 s** for the whole test suite of a task, including
  interpreter start-up and the submission's import. Reasonable solutions finish all tests in well
  under 0.1 s (the references take 10-40 ms), so the margin is about 100×. The limit only rejects
  non-terminating or grossly inefficient code (exponential/naive algorithms on the inputs named below).
  A verify call therefore takes about 0.05 s normally and at most about 10-15 s.
- Any of the following → FAIL: syntax error, missing or non-callable function, exception on any
  test, wrong value or type on any test, timeout, crash (`os._exit`, segfault, MemoryError), or
  garbled output. `verify` catches everything and never raises.

**Output comparison / types.** Values must have the type the statement asks for. Equal values of a
different Python type are not enough:
- `bool` results: Python `bool` or `numpy.bool_`. `0`/`1` are rejected.
- integer results: Python `int` (not `bool`) or any `numpy.integer`. Floats are rejected, even if
  they are integral, except in P128 (see below).
- list results: must be a `list`, not a tuple, set, generator or `ndarray`, with elements of the
  required type. Tuple results (P112) must be a `tuple`.
- real-number results (P002, P032): `int`, `float` or numpy int/float, which must be finite.
- strings are compared exactly (`"YES"`, not `"Yes"`).
Subclasses of `int`/`float`/`str`/`list`/`tuple` are treated as their base type.

**Input domain policy.** Tests only use inputs the statement clearly allows. Where the statement
leaves behaviour open (different reasonable readings give different answers), those inputs are left
out and the omission is listed below. Edge cases with a clear answer are included: empty lists,
single elements, exact ties.

## Per-task decisions

### P000 `has_close_elements(numbers, threshold)` — 108 tests
- Inputs: lists (length 0 to 400) of floats in about [-1000, 1000] with 0 to 3 decimals. Threshold is
  a positive float.
- Expected: `True` iff some pair has `abs(a-b) < threshold`. "Closer than" is strict, so a distance
  exactly equal to the threshold gives `False`. These ties are tested only with exactly representable
  values, e.g. `([1.0, 2.0, 3.0], 1.0) -> False`. `<=` solutions therefore FAIL.
- Random tests whose closest distance is within 1e-7 of the threshold are dropped. There the answer
  would depend on floating-point rounding rather than on the algorithm.
- Includes the HumanEval asserts, empty and single-element lists (→ `False`), duplicates, and
  negative numbers. Result must be `bool`.

### P002 `truncate_number(number)` — 69 tests
- Inputs: positive floats from 0.001 to about 1e9 with at most 6 decimals, including integral floats
  (→ 0.0). Values whose `str()` would use scientific notation are avoided.
- Expected `x - floor(x)`. Accepted if `|got - expected| <= 1e-6`, matching HumanEval's tolerance.
  Any real numeric type is allowed.

### P006 `parse_nested_parens(paren_string)` — 70 tests
- Inputs: one or more groups separated by **single** spaces, with no leading or trailing spaces.
  Each group is a non-empty balanced parenthesis string wrapped in one outer pair; nesting depth goes
  up to 40.
- Not tested (ambiguous): the empty string, multiple, leading or trailing spaces (`split()` and
  `split(' ')` disagree), and unbalanced input.
- Result: `list` of `int` depths.

### P009 `rolling_max(numbers)` — 62 tests
- Inputs: lists of ints, including the empty list, **negative numbers** (a running max that starts
  at 0 is wrong), large ints, and one list of 2000 elements. Result: `list` of `int`.

### P022 `filter_integers(values)` — 50 tests
- Inputs: lists mixing ints (including negative ints, 0 and 10**20) with floats (including integral
  floats such as `3.0`), strings such as `'5'`, None, lists, dicts, tuples, sets, frozensets, bytes
  and complex numbers.
- Expected: the elements whose type is `int`, in their original order. `3.0` is not an integer
  value here, because the task filters Python values by type.
- **`bool` values are never used.** Whether `True` counts as an integer is ambiguous: `isinstance`
  says yes, `type(...) is int` says no.
- Result: `list` of `int`.

### P023 `strlen(string)` — 46 tests
- Inputs: the empty string, whitespace, newlines, ASCII, and non-ASCII code points (é, 中, Greek).
  Emoji and combining sequences are excluded, since "length" could then mean graphemes.
- Expected: `len(string)`, i.e. code points, so byte counts FAIL. Result: `int`.

### P032 `find_zero(xs)` — 95 tests
- Inputs: even-length coefficient lists with a non-zero leading (highest-degree) coefficient, so a
  real root is guaranteed:
  - 70 HumanEval-style random lists: 2, 4, 6 or 8 integer coefficients in [-10, 10], zeros replaced
    by 1;
  - the two doc examples;
  - lists with zero interior or constant coefficients, e.g. `[1,0,0,1]`, `[0,1]`, `[-8,0,0,1]`;
  - polynomials with multiple roots, e.g. `(x-1)^3`, `(x-1)^2 (x+2)`;
  - float coefficients;
  - a few larger roots or coefficients: roots up to 750 in magnitude, e.g. `[-500, 1]`, `[750, -1]`,
    `[-2000, 3, 0, 1]`.
  The statement does not bound the coefficients, so a search confined to a fixed interval such as
  [-100, 100] is incorrect.
- Acceptance: any zero is fine. The result must be a finite real number (complex → FAIL) satisfying
  **either** (a) `|poly(xs, x)| <= 1e-4`, using the statement's `poly` (HumanEval's criterion),
  **or** (b) the exact polynomial (`Fraction` arithmetic) changes sign or vanishes on
  `[x - d, x + d]` with `d = 1e-6 * max(1, |x|)`. Criterion (b) accepts accurate roots of steep
  polynomials where float evaluation cannot reach 1e-4.
- Expected values are not stored; the grader checks the returned x directly. Mutating `xs` is fine.
- Not tested: odd-length lists, a zero leading coefficient, and the empty list (outside the
  statement's contract).

### P039 `prime_fib(n)` — 16 tests
- Inputs: n = 1 … 11, plus a few repeats. n=11 gives 2971215073; HumanEval tests up to 10. n ≥ 12
  (≈1e17) is excluded because trial division up to √p, the usual correct approach, would be too slow.
- A table hard-coded only up to n=10 FAILs. An `is_prime` that loops up to p (not √p) times out at
  n=10/11 and FAILs. Result: `int`.

### P052 `below_threshold(l, t)` — 68 tests
- Inputs: lists of ints, including negative ints, some floats, and the **empty list** (→ `True`,
  vacuous truth). `t` is an int.
- Equality (`x == t`) is not "below" → `False`. Result: `bool`.

### P063 `fibfib(n)` — 38 tests
- Inputs: n = 0 … 30, 35, 40, 50, 64, 77, 90, 100. Expected values are exact big ints.
- The statement explicitly asks to "**efficiently** compute" the n-th element. Within the 10 s limit,
  any polynomial-time solution passes: iterative, memoised, or `lru_cache` recursion, whose depth stays
  ≤ 100 frames, far below the default recursion limit. The naive exponential triple recursion cannot
  finish n ≥ 30 and FAILs. Float/closed-form approximations FAIL through exactness. Negative n is not
  tested. Result: `int`.

### P076 `is_simple_power(x, n)` — 168 tests
- Inputs: **positive integers only** (x ≥ 1, n ≥ 1). Zero and negative values are excluded: the
  statement gives no semantics for them, and the canonical loop would not terminate for n=0.
- Expected: True iff `x == n**k` for some integer k ≥ 0. So x=1 → True for every n, including n=1.
  For n=1, only x=1 → True.
- Includes the doc and HumanEval cases, powers that floating-point logs get wrong (`243, 3`), cases
  with n > x, and bases that are perfect powers (`729, 9`; `27, 9`). It also includes big powers and
  their ±1 neighbours up to about 10**22 (`2**60 + 1, 2`; `10**18 + 1, 10`). The neighbours catch
  "log is within 1e-9 of an integer" answers that skip an exact check. An `int(log)` truncation FAILs.
- Result: `bool`.

### P099 `closest_integer(value)` — 92 tests
- Inputs: plain decimal strings with an optional leading `-` and an optional `.digits` part (1 to 5
  digits, sometimes with trailing zeros such as `"2.50"` or `"7.5000"`), magnitude ≤ 1e6. They include
  many exact `.5` ties of both signs, integer strings (`"10"`, `"100"`, `"-20"`), and `"0"`.
- Not tested: `+` signs, exponents, leading or trailing dots, whitespace, and `"-0"`.
- Expected: nearest integer, with ties rounded away from zero (computed exactly with `Decimal`).
  Banker's rounding and `int(x + 0.5)` FAIL.
- Result must be an **int**. A float such as `15.0` FAILs: the statement says it "returns the closest
  integer", and its doctest output is `10`, not `10.0`.

### P102 `choose_num(x, y)` — 75 tests
- Inputs: **positive integers** only, up to 100000, in both orders (x > y → -1), and x == y both
  even and odd. Floats are not tested: the statement says "numbers", but its examples and the
  reference use ints.
- Expected: the largest even integer in [x, y], else -1. Ranges are small enough for O(y-x) loops.
  Result: `int`.

### P112 `reverse_delete(s, c)` — 77 tests
- Inputs: lowercase ASCII strings. `s` may be empty, and `c` may be empty, have repeated characters,
  or contain characters not in `s`. Mixed case is not tested.
- Expected: `(s with every char occurring in c removed, result == result[::-1])`.
- Must be a **tuple** `(str, bool)`. A list FAILs, because the statement says tuple.

### P123 `get_odd_collatz(n)` — 83 tests
- Inputs: n = 1 … 40, powers of two up to 2**40, classic long chains (27, 97, 871, 77031, 837799),
  and random n up to 1e7. Only n whose chain has ≤ 600 steps are used, so recursive solutions do not
  hit the default recursion limit.
- Expected: sorted list of the distinct odd terms, including 1. Collatz(1) = [1].
- Result: `list` of `int`. A set or tuple FAILs.

### P124 `valid_date(date)` — 208 tests
- Rules exactly as stated:
  - non-empty;
  - format `mm-dd-yyyy`;
  - month 1-12;
  - day 1-31 for months 1,3,5,7,8,10,12, day 1-30 for months 4,6,9,11, and day 1-29 for February
    **in every year**, so `02-29-2001` → True;
  - no other checks (no leap-year rule, no year range).
- Inputs:
  - the doc and HumanEval cases;
  - all month/day boundaries (`01-31`, `03-30`, `04-30` → True; `04-31`, `02-30` → False);
  - 120 random strictly formatted `mm-dd-yyyy` strings with month 0-13, day 0-32 and year
    1000-9999;
  - malformed strings: wrong separators, `yyyy-mm-dd`, missing or extra parts, letters, the empty
    string.
- **Ambiguity filter:** a test is kept only if a strict reading (exactly 2-2-4 ASCII digits) and a
  permissive reading (`strip().split('-')` + `int()`) agree. So single-digit months or days
  (`4-5-2000`), surrounding whitespace, signs and non-4-digit years are never tested. The doc example
  `04-0-2040` is invalid either way, because day 0 is out of range.
- Consequences: solutions based on `datetime` (which reject Feb 29 in non-leap years) FAIL. The
  original HumanEval canonical solution FAILs too: its operator-precedence bug rejects every day > 29.
- Result: `bool`.

### P126 `is_sorted(lst)` — 103 tests
- Inputs: lists of non-negative ints (the statement's assumption), including empty and single-element
  lists. Sorted lists have each value at most twice (→ True) or contain a value 3+ times (→ False);
  some are unsorted.
- Expected: non-decreasing **and** no value occurs more than twice. Result: `bool`.

### P127 `intersection(interval1, interval2)` — 149 tests
- Inputs: two tuples of ints `(start, end)` with start ≤ end and coordinates within about ±1e5. Most
  coordinates are small, and there are deliberate prime and non-prime overlap lengths up to 99991.
- Expected: length = `min(ends) - max(starts)`, matching the statement's example where (2, 3) has
  length 1. Answer "YES" iff that length is prime, otherwise "NO" (including no or touching overlap).
  Lengths are small enough for O(length) primality loops. Result: the exact string `"YES"`/`"NO"`.

### P128 `prod_signs(arr)` — 66 tests
- Inputs: lists of ints (with zeros and negatives, up to 1e9 in magnitude) and the empty list
  (→ `None`).
- Expected: `sign_product * sum(|x|)`; an empty list must return exactly `None`.
- Numeric comparison: int, numpy int, or a float equal to the exact integer. A float is allowed here
  because the statement's examples are written as `prod_signs(...) == -9`. Result is `None` only for
  the empty list.

### P135 `can_arrange(arr)` — 73 tests
- Inputs: lists of **distinct** ints, including negatives, and also empty, singleton, sorted and
  reverse-sorted lists.
- Expected: the largest i with `arr[i] < arr[i-1]`, else -1. Result: `int`.

## Note on the provided reference answers (`ref_A`)
All 20 reference files were run through the grader. 18 PASS and two FAIL. Both failures are real
errors in the references, not grader problems:
- **P032** — the reference's "Horner" loop computes `result = xs.pop() + result*result`, which is
  not a root finder. `find_zero([1, 2])` returns `3` (should be -0.5), and `find_zero([-6, 11, -6, 1])`
  returns `4853210`. Both doc examples fail.
- **P124** — the reference's month table has 29 days for April (`[31, 29, 31, 29, …]`), so it
  rejects `'04-30-2000'`. Rule 2 of the statement allows 1-30 days for month 4.
The grader follows the problem statement, so it rejects these two references.

## Testing done
- All `ref_A` files: 18 PASS; P032 and P124 FAIL, as explained above.
- 95 hand-written submissions (correct alternatives plus deliberate bugs) gave the expected verdict
  in every case, on Python 3.12 + numpy 2.2. They covered:
  - off-by-one, `<` vs `<=`, wrong types (tuple/list/int-for-bool/float-for-int), banker's rounding,
    `datetime`, naive recursion, and slow primality;
  - fixed search intervals, Newton from 0, hard-coded tables, and missing functions;
  - syntax errors, import-time crashes, infinite loops, `os._exit`, memory bombs, faked stdout,
    `fork`, and module-level `sys.exit`/`input`;
  - numpy return types.
- Mutation sweep: 253 operator/constant mutants of the passing references. All 83 survivors were
  checked by hand and are equivalent on the allowed input domain, e.g. Miller-Rabin base constants,
  `>` vs `>=` in a running max, `<` vs `<=` on distinct values.
