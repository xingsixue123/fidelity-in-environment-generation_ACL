# Grader decisions (batch_1)

Files: `verifier.py` (entry point `verify(task_id, code)`), `runner.py` (child-process harness),
`tests/<id>.json` (test inputs and expected values), `build_tests.py` (ground truths and input generators
used to produce `tests/`; not needed at grading time), `dev/` (my own checks: the 60 graded examples and 77
extra programs).

## What the reference grader appears to be

The graded examples point to a HumanEval+-style grader. The evidence:

* failing calls are the docstring/base tests followed by extra edge-case tests (`parse_nested_parens('')`,
  `truncate_number(1e-323)`, `is_simple_power(-2, -2)`, `closest_integer('-578000000007654321.12345')`, ...);
* expected values come from a ground-truth implementation, including its float quirks
  (`-578000000007654272`, not the exact `-...321`);
* a time limit of **4.0 s per call**;
* comparison by `==` with float tolerance; `find_zero` is judged by an oracle, not by the expected value.

My grader copies this: ground-truth implementation → expected values; the first wrong/raising/slow call gives FAIL.
With my test sets, all 60 graded examples get the reference verdict.

## Execution (all tasks)

* One fresh interpreter per `verify` call: `sys.executable -s -P -B runner.py`. It runs with an empty temp dir as
  cwd, stdin empty, stdout/stderr discarded, its own session (the whole process group is killed afterwards),
  `PYTHONHASHSEED=0`, and rlimits of 4 GiB address space, 16 MB file size and ~37 s CPU. The submission is never
  compiled or executed in the grader's process.
* The program is `exec`'d as-is in a fresh namespace with `__name__ == "__solution__"`. Top-level code runs
  (prints are discarded); `if __name__ == "__main__":` blocks do not. No implicit imports are added, so a missing
  `from typing import List` is a load failure (as in P006 example 2). Any exception or `SystemExit` while loading,
  or a missing or non-callable entry point, gives FAIL.
* Time: loading may take ≤ 10 s. Each call may take ≤ 4.0 s (measured in the child; the parent also kills the
  child after 5 s without a result). A whole `verify` is capped at 27 s.
* All tests run in one process in a fixed order (state carried between calls is allowed, as in the reference).
  Each call gets fresh arguments rebuilt from a Python literal, so input mutation never leaks between tests.
* Results come back as type-tagged JSON (no pickle/eval). Objects of unknown types become "opaque" values that
  equal nothing, so an object whose `__eq__` always returns True cannot pass. numpy scalars stay numpy scalars,
  big ints are sent as hex, and outputs over 200k nodes or 32 MB count as wrong.
* **Comparison** (same rule as EvalPlus): accept if `out == exp`. Once an expected value is a float, or a
  list/tuple of floats (an empty list counts), float mode stays on for the remaining tests of that task. In float
  mode a non-identical output must have exactly the same type and length and satisfy
  `np.allclose(out, exp, rtol=1e-7, atol=1e-6)`. Consequences: `True == 1` and `7.0 == 7` are accepted; a list
  where a tuple is expected, `0` for `None`, or `np.float64` where a non-identical float is expected are rejected.
* `verify` catches everything and returns "FAIL" for unknown task ids, non-string code or internal errors.

## Per task

Valid inputs are what the statement allows. Where the statement is vague I followed the examples' evidence and
the ground-truth behaviour, and say so below. "Base" means the docstring examples plus the usual HumanEval check
cases.

**P000 has_close_elements**: inputs are lists of floats (0–25 items, negatives allowed) and a threshold > 0.
"Closer than" means strictly `<` (example 1 shows `<=` failing on `([1.0,2.0,3.0,4.0,5.0], 1.0)`). There are 172
tests, many with the threshold exactly equal to the smallest pairwise distance, plus empty and single-element
lists.

**P002 truncate_number**: inputs are positive floats, including subnormals (`1e-323`, `5e-324`), huge values
(`1e300`, max float), exact integers and values whose repr uses an exponent. The expected value is `number % 1.0`,
compared with the float tolerance above. String-splitting solutions fail (as in the reference).

**P006 parse_nested_parens**: inputs are space-separated balanced groups, plus `''` → `[]` (evidence), and 3
cases with double, leading or trailing spaces. The ground truth splits on `' '` and drops empty groups, so empty
groups are ignored; I took "separated by spaces" to allow this.

**P009 rolling_max**: inputs are int lists, including `[]`, all-negative lists (evidence) and big ints. A list
must be returned (a tuple fails).

**P022 filter_integers**: inputs are mixed lists (ints, floats, strings, None, lists, dicts, tuples, sets, bytes,
complex, bools). Expected is `type(x) == int`, so **bools are excluded** (evidence:
`[True, False, None, 0, -10, ...]` → `[0, -10]`).

**P023 strlen**: inputs are any strings, including whitespace-only, newlines/tabs, non-ASCII and emoji (length
in code points, i.e. `len`).

**P032 find_zero** (special oracle, deliberately reproducing the reference). Inputs are even-length coefficient
lists with a nonzero last coefficient: the two docstring cases, 100 HumanEval-style random polynomials
(coefficients in [-10,10] with 0 replaced by 1, 2–8 coefficients), and the two large-coefficient degree-11
polynomials from the examples. A call passes iff `|poly(xs, out)| <= 1e-6`, where `xs` is **the argument list
as it is after the call** and `poly` is the statement's `sum(coeff * math.pow(x, i))`.
* Example 3 passes in the reference only because it empties `xs` (so the residual is 0). Examples 1 and 2 fail
  with residuals of 2.3e-3 and 1.3e-3.
* For `[9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1]` (only real root ≈ 17.3125) no double gets
  |poly| ≤ 2e-3. So, like the reference, this grader fails essentially every submission that doesn't mutate
  `xs`, even a perfectly accurate one. I kept this on purpose because the examples show it.
* The residual depends on CPython 3.12's compensated float `sum()` (under ≤3.11, example 1's residual is exactly
  0.0 and it would pass). The grader evaluates `poly` with an exact emulation of 3.12's summation, checked to be
  bit-identical on 200k random cases, so verdicts don't depend on the interpreter running the grader.

**P039 prime_fib**: n = 1..12 (prime Fibonacci numbers up to 99194853094755497, evidence: n=12 is tested). With
4 s per call, plain trial division fails on n=12 (as in the reference); Miller–Rabin or a lookup table passes.

**P052 below_threshold**: inputs are int lists (a few with floats) and an int threshold. Strict `<`; `[]` → True
(evidence).

**P063 fibfib**: n = 0..25, then up to 300 (including 57, from the evidence). Naive exponential recursion times
out. I capped n at 300 so that memoised recursive solutions stay within the default recursion limit; I had no
evidence of larger n.

**P076 is_simple_power**: inputs are integer pairs; negative x and n are allowed (evidence: `(-2,-2)` → True),
and so are n = 0, ±1, x = 0 and big powers (2^50, 3^30, 7^20). Expected: True iff `n**k == x` for some integer
k ≥ 0. So x = 1 is always True, n = 0 → x ∈ {0, 1}, n = 1 → x = 1, and n = -1 → x = ±1. This matches the PASSing
example 3. `(82, 1)` (evidence) makes `while n**p <= x` loops time out.

**P099 closest_integer**: inputs are decimal strings: integers, 1–4 decimals, exact `.5` ties (both signs),
trailing zeros (`"14.50"`, `"10.0"`) and a few magnitudes above 2^53. Expected values follow the canonical
**float-based** algorithm (strip trailing zeros, ties away from zero, otherwise `round(float)`). Evidence:
`'-578000000007654321.12345'` → `-578000000007654272`, so exact Decimal/Fraction answers fail there. I avoided
strings where the float-based and exact readings disagree about a tie (e.g. `'2.50000000000000001'`), because I
had no evidence for them.

**P102 choose_num**: inputs are positive int pairs, including x > y, x == y (even/odd) and ranges up to 10^6
wide. (A `range(x, y+1)` scan PASSed in the reference, so the reference has no huge ranges.)

**P112 reverse_delete**: inputs are short ASCII strings, empty s and/or c, and palindromes. A **tuple** is
required (a list fails under `==`).

**P123 get_odd_collatz**: inputs are positive ints up to 9999999999999999999999999999999999 (evidence). Exact
integer arithmetic is expected (float `n/2` fails on huge n), and the result list contains 1.

**P124 valid_date**: inputs are strings. The ground truth is **strict**: exactly `[0-9]{2}-[0-9]{2}-[0-9]{4}`,
month 1–12, days 1–31 / 1–30 for months 4, 6, 9, 11 / 1–29 for Feb (any year, no leap-year rule). Tests include
31-day months on day 31, `'01-30-2000'`, single-digit parts (`'3-11-2000'`, `'03-1-2000'`), 3- or 5-digit years,
extra parts (`'01-04-2022-32-2000'`, evidence), wrong separators, letters and `''`. Why strict: the PASSing
example 3 rejects any non-2-2-4 format and accepts day 31 in January. It could not have passed against the
original canonical solution (which rejects every day > 29 and accepts `'3-11-2000'`) on a mutation-heavy test
set, so I treat the reference ground truth as the strict reading of the statement. Years are 4 digits, mostly
1900–2100, some 1000–9999.

**P126 is_sorted**: inputs are lists of non-negative ints. True iff non-decreasing and no value appears 3+ times
(`[1,2,2,3,3,4]` → True, `[1,2,2,2,3,4]` → False).

**P127 intersection**: inputs are pairs of `[start, end]` (start ≤ end), as tuples in base tests and lists
elsewhere (evidence). The length is `min(ends) - max(starts)` (statement example: (2,3) has length 1). "YES"
iff the length is prime. Lengths go up to ~2.1e9 (`1000000021` from the evidence, `2^31-1`), so trial division up
to n times out while √n trial division passes.

**P128 prod_signs**: inputs are int lists with zeros, negatives and big ints; `[]` → `None` (returning 0 fails).

**P135 can_arrange**: inputs are lists of distinct ints (statement guarantee), including `[]`, length 1,
descending lists and a drop at index 1 (`[6, 0, 1, 2, 3]`, evidence). Returns the largest i with
`arr[i] < arr[i-1]`, else -1.

## Known risks

The reference's exact hidden inputs are unknown. These choices are educated guesses and could disagree with it on
some submissions:
* n = 0 / n = -1 cases in P076;
* extra-space cases in P006;
* strict date format in P124;
* the n ≤ 300 cap in P063;
* how close timing-sensitive solutions (P039, P127) come to the 4 s limit on a different machine.
