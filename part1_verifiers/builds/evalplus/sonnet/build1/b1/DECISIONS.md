# DECISIONS — grader for batch_1

`verifier.py` is self-contained (stdlib only; numpy is not needed by the grader). `verify(task_id, code)` never raises.
Unknown task id, non-`str` code, or any internal error gives `"FAIL"`.

## How a submission is run

* One fresh subprocess per `verify` call (`sys.executable`, `-P -B` on 3.11+, cwd = private temp dir, stdin/stdout/stderr
  = /dev/null, own session so the whole process group is killed afterwards). The harness is written to the temp dir.
* The harness sets rlimits (address space 4 GiB, CPU time, file size 64 MiB, no core dumps), then `exec`s the
  submission in a fresh module namespace named `submission`. `__name__` is therefore *not* `"__main__"`, so
  `if __name__ == "__main__":` demo/doctest blocks are skipped. It then calls the target function once per test input
  and writes the type-tagged JSON results to a file. Stdout noise from the submission is irrelevant.
* The grader process only reads that JSON file. It never executes submitted code and never unpickles anything.
  Expected values come from reference implementations inside `verifier.py`.
* Time limit: 8 s wall clock for the whole task (12 s for P039). Correct solutions need about 0.05 s, so this leaves
  plenty of margin and still fits in the "a few seconds" budget. A hang costs one timeout.
* The statement's preamble (its `import`/`from typing import ...` lines, and `poly` for P032) is executed in the
  namespace *before* the submission. A submission that uses `List` or `poly` without redefining them is therefore not
  penalised: those names are part of the problem statement. Names the statement does not provide, e.g. `math` in most
  tasks, must be imported by the submission.
* PASS needs every test input to return the expected value. Any exception, unencodable return value, timeout,
  missing function, syntax or import error, or `sys.exit`/`os._exit` is FAIL. A single exception ends the run early
  (all test inputs are valid, so an exception is a failure).

## Comparison policy (all tasks unless stated)

* Return types follow the signature/statement. `bool` results must be a real `bool` (or a numpy bool); `1`/`0`/
  truthy objects are rejected. `list` and `tuple` are distinct (P112 asks for a tuple, the others for lists). Strings
  must be `str`. `None` must be `None`. Generators, iterators, `filter` objects and numpy arrays are not lists, so FAIL.
* Numbers: an `int` and a `float` that are numerically equal are interchangeable, so `14.0` is accepted for `14`
  (HumanEval-style `==`). Exact comparison, no tolerance, except P002 (1e-9) and P032 (see below). A `bool` is never
  accepted where a number is expected. numpy scalars (`np.int64`, `np.float64`, `np.bool_`) are converted to Python
  scalars first.
* Test inputs are fixed (seeded RNG), deterministic, and contain: the docstring examples, hand-made edge cases,
  exhaustive small domains where cheap, and random cases. Arguments are fresh copies for every call.
* Policy for ambiguous inputs: if two reasonable readings of the statement give different answers, that input is *not*
  tested (this avoids failing a defensible solution). Inputs where the statement is clear are tested even if the
  common reference solution is sloppy there.

## Per task

**P000 has_close_elements** — "closer than threshold" is strict: `abs(a-b) < threshold`. Boundary cases
(difference exactly equal to the threshold, using exactly representable floats) must give `False`. Inputs: empty and
singleton lists, duplicates, unsorted lists (rules out comparing only neighbours in input order), self-comparison traps
(well-separated values must give `False`), thresholds at 0.5x..2x the minimal gap. Threshold is always > 0.

**P002 truncate_number** — expected `x % 1.0`. Inputs are positive floats (0 < x < 1e6, including integers
stored as floats such as 100.0 and tiny values such as 1e-5). Tolerance 1e-9 (relative to max(1,|expected|)), so
`x - int(x)` / `x % 1` / `x - floor(x)` pass but `round(...,2)` fails.

**P006 parse_nested_parens** — inputs are groups of balanced parentheses separated by exactly one space (1..6 groups,
depth up to 40). Expected: list of maximum depth per group. Not tested (ambiguous): empty string, leading/trailing/
repeated spaces.

**P009 rolling_max** — list of ints (negative numbers, huge ints, empty list -> `[]`). Result must be a `list`.

**P022 filter_integers** — "integers" = values of Python type `int`. The pool has strings, fractional floats, `None`,
lists, tuples, dicts, negative/huge ints. Not tested (ambiguous): `bool` (a subclass of `int`) and integral floats such
as `3.0`.

**P023 strlen** — `len(s)` for ASCII, non-ASCII, emoji (code points, not bytes), NUL, newlines, empty and long strings.

**P032 find_zero** — valid inputs: even-length list with non-zero last coefficient (the only case for which the
statement guarantees a root): canonical-style random lists (coefficients in [-10,10], length 2..8), lists containing
zero coefficients, a few float-coefficient lists, and fixed cases (`[1,2]`, `[-6,11,-6,1]`, `x^3`, roots of
magnitude ~1000 for low-degree polynomials, ...). PASS iff the returned number is a finite real (int/float, not
bool) `x` with `|poly(xs, x)| < 1e-4`, evaluated *exactly* with `fractions.Fraction`, the same tolerance as the
HumanEval check. Any root is accepted. Test polynomials are kept moderate (coefficients <= 10 for high degrees) so
that double precision can reach the tolerance; the grader uses its own `poly`, so a submission that redefines `poly`
cannot influence the check. Not tested: triple roots away from 0 (numerically ill-conditioned, would punish e.g.
`numpy.roots`-based solutions), odd-length lists, huge roots with high-degree polynomials.

**P039 prime_fib** — n = 1..11: 2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073 (hard-coded,
verified with an independent trial-division generator). n >= 12 (99194853094755497, ...) is not tested: plain
trial division would need ~3e8 steps, and the statement does not ask for big-number primality tests. So a solution
with float (Binet) Fibonacci numbers is not distinguished from an exact one in this range.

**P052 below_threshold** — strict `<` (an element equal to `t` gives `False`). Empty list -> `True`. Negative values,
float elements, 1-element lists, threshold at max, max+-1.

**P063 fibfib** — n = 0..30 and 35, 40, 50, 60, 75, 100, 150, 200, 300 (big ints). n >= 35 makes the naive
exponential recursion time out, which the statement ("efficiently") excludes. n <= 300 keeps a memoised recursive
solution within Python's default recursion limit. Exact integer comparison (a float result fails from about n = 60 on).

**P076 is_simple_power** — valid inputs: integers x >= 1, n >= 1. `x = n**k` for an integer `k >= 0` (so `x == 1` is
always `True`, `n == 1` gives `True` only for `x == 1`). Tested: exhaustive 1<=x<=130, 1<=n<=12; for n = 2..10 all
`n**k`, `n**k+-1`, `n**(k+1)`; big values such as `2**100`, `3**200`, `10**18`, `10**18+1` (floating point `log`
based solutions fail e.g. `(243, 3)`). Not tested: x = 0, negative x or n, n = 0 (statement does not define them and
natural loops hang). Result must be a bool.

**P099 closest_integer** — input: decimal strings (optional `-`, up to 6 integer digits, up to 4 fractional digits,
trailing zeros allowed), expected via `Decimal.quantize(ROUND_HALF_UP)` = ties away from zero. Ties such as
`"14.5"`, `"-14.5"`, `"0.5"`, `"-0.5"`, `"2.5"` are included, so `round()`, `floor(x+.5)` and `int(x+.5)` fail. Not
tested: exponent notation, leading `+`, leading/trailing `.`, whitespace, more than ~16 significant digits (float
parsing would be wrong in the reference-style solutions).

**P102 choose_num** — positive integers (x, y >= 1; floats are not tested). Exhaustive 1..30 x 1..30 plus large values.
`x > y` gives -1 even if `y` is even.

**P112 reverse_delete** — returns a `tuple` `(string, bool)`. Matching is case-sensitive, characters are compared
literally; the palindrome check is on the exact resulting string (no normalisation of case or spaces); an empty result
is a palindrome (`True`). Empty `s` and/or `c` are tested.

**P123 get_odd_collatz** — n = 1..60 plus selected/random n <= 2e5 whose Collatz path has <= 300 steps (keeps recursive
solutions within the default recursion limit). Expected: sorted list of the odd values of the sequence including `n`
(if odd) and `1`. Float elements with integral values (from `n/2`) are accepted by the numeric policy above.

**P124 valid_date** — only inputs where the strict reading of "mm-dd-yyyy" (exactly `dd-dd-dddd`, ASCII digits) and the
lenient `int()`-based reading agree are tested. Day limits follow rule 2 literally: February accepts up to 29
*in every year* (so `02-29-2001` is `True`; `datetime`-based solutions fail), months 4/6/9/11 up to 30, others 31,
day >= 1, month in 1..12. Tested: a month x day grid (month 00..99 incl. 13/14/19/20/99, days 00..99), wrong
separators, wrong order (`2020-06-04`), extra/missing parts, non-numeric parts, letters inside the year, empty and blank
strings. Not tested (ambiguous): non-padded fields (`3-1-2000`), years that are not 4 digits or are `0000`, surrounding
whitespace, signs, non-ASCII digits.

**P126 is_sorted** — non-negative ints. `True` iff non-decreasing and no value occurs more than twice (examples:
`[1,2,2,3,3,4]` is `True`, `[1,2,2,2,3,4]` is `False`). Empty list -> `True`. Exhaustive over all lists of length <= 5 with
values in {0,1,2}, plus random lists with duplicate pairs/triples and swaps.

**P127 intersection** — tuples of ints, start <= end. Length = `min(ends) - max(starts)`. `"YES"` iff the
intervals intersect (`max start <= min end`) and the length is prime (so length 0 and 1 give `"NO"`; a single common
point is length 0). Exact strings `"YES"`/`"NO"`. Includes disjoint intervals whose gap is a prime number (traps
for `abs()`), identical intervals, containment, touching intervals, negative coordinates, lengths up to 1000003.

**P128 prod_signs** — expected `None` for `[]` (checked with `is None`); otherwise `sum(|a|) * product(sign(a))`, which
is `0` if any element is 0. Fixed cases + random arrays with/without zeros and negatives, up to 60
elements.

**P135 can_arrange** — arrays of distinct integers (negative allowed). Expected: the largest `i >= 1` with
`arr[i] < arr[i-1]`, else -1 (also for empty/single arrays). All permutations of 0..6 elements plus random arrays.

## Things deliberately not checked

* Mutation of the argument list, printing, and speed beyond the time limit.
* Behaviour on inputs outside the stated domain (negative n for P063, odd-length lists for P032, etc.).

## Self-tests (`selftest/`)

`selftest/solutions.py` has independently written correct solutions (canonical, alternative styles, solutions that
rely on statement-provided names, solutions with `__main__` blocks) and about 115 deliberately wrong ones (off-by-one,
wrong boundary, banker's rounding, float `log`, naive recursion, wrong type, hang, syntax error, missing function,
...). `python3 selftest/run.py` checks that every correct one gives PASS and every wrong one FAIL (current result: 0
problems). `python3 selftest/robustness.py` runs hostile programs (huge prints, exit at import, allocation bombs,
infinite loops, patching `json`, background children, ...) through the grader. The grader was developed on Python
3.10 (no numpy installed there), the target is 3.12: the code uses only the stdlib, and `-P` is passed only when running
on >= 3.11.
