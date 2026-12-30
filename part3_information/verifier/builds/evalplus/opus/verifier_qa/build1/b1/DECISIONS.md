# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"` (and `verify_detail`, which also
returns a human-readable reason). The test data is `tests_data.json`. It is generated deterministically
(fixed seeds) by `tools/make_tests.py`, which also contains the reference implementations.
`tools/selftest.py` holds 149 self-test submissions (correct, subtly wrong and misbehaving) with their
expected verdicts. All of them currently get the expected verdict (`python3 tools/selftest.py`).

The task owner's answers are followed exactly. Where they were silent (main guard, tampering, memory
and process caps, reproducibility), the choice and the reason for it are given below.

## 1. How a submission is run

* Each `verify` call starts one fresh child process: `sys.executable -c <runner> <fd> <workdir>`. The
  child runs in a new, empty temp directory (deleted afterwards), with stdin = `/dev/null` and
  stdout/stderr discarded. It gets its own session/process group, and the whole group is SIGKILLed when
  grading ends, so leftover threads and subprocesses die with it.
* **No repairs.** The code runs exactly as submitted: no markdown/prose extraction, no added imports
  (an annotation `List[...]` without `from typing import List` is a NameError and FAILs), and no
  body-only completions. A syntax error or an exception at load time is a FAIL. The only
  normalisation is dropping a leading UTF-8 BOM, which `python file.py` also accepts.
* **`if __name__ == "__main__":` blocks do not run** (owner left this open). The program is executed
  as a module named `submission` (registered in `sys.modules`). Rationale: what is graded is the
  function. A demo or self-test block (`input()`, a wrong `assert`, a slow example) is not part of it,
  and importing the file would not run it either. Top-level code outside the guard does run, so a bare
  top-level `input()` raises EOFError and FAILs.
* After loading, the grader calls whatever is bound to the task's function name, so `strlen = len`
  works and the last binding wins. A missing or non-callable binding is a FAIL.
* All tests run sequentially in one process, in a fixed order, with positional arguments. Argument
  objects are built from literals *before* the submission is loaded, one fresh object per test.
  Mutating an argument is allowed and is not checked. `intersection`'s intervals are lists.
  Grading stops at the first failing test.
* Any exception from the function is a FAIL, including SystemExit, KeyboardInterrupt and
  RecursionError. So is `os._exit` or a crash. The default recursion limit (1000) is left unchanged,
  and the runner adds only 2 frames below the submission.
* `breakpoint()` is disabled (`PYTHONBREAKPOINT=0`), so a leftover debugging call does not hang or
  fail a correct function.
* **Reproducibility** (owner left this open): the tests are fixed, `PYTHONHASHSEED=0`, `random.seed(0)`
  is called before the submission loads, and every submission runs exactly once with no retries. The
  same code therefore gets the same verdict, except when its run time sits right at a time limit.

## 2. Time limits

* **4 s wall clock per test input**, measured by the parent from the previous result (owner: max(4 s,
  4x the reference time), and every reference call takes milliseconds). Going over it on any input is a
  FAIL, with no retry.
* Loading (interpreter start plus the submission's top-level code): 10 s.
* **Hard cap of 28 s per `verify` call.** The owner's grader has no whole-submission budget, but the
  README limits a call to about 30 s. With at most 160 tests per task, the cap only matters if a
  submission averages more than about 0.17 s per input. In practice correct solutions take 0.05 to 1.5 s
  for a whole task.

## 3. Resources and isolation (owner left open)

* Memory: the child's RSS is checked at least every 50 ms; above **2 GiB** it is a FAIL. RLIMIT_AS is
  deliberately not used, because numpy/OpenBLAS reserve large virtual address ranges on many-core
  hosts and would break. BLAS/OpenMP thread variables are set to 1.
* `RLIMIT_FSIZE` = 64 MiB and no core dumps. There is no process-count limit (RLIMIT_NPROC is
  per-user and would interfere with other processes); the process-group kill cleans up instead.
* Threat model: accidental misbehaviour (infinite loops, crashes, prints, huge allocations, exits,
  stray threads or subprocesses, writing files) plus cheap spoofing. To that end:
  * the child receives **only test inputs, never expected outputs**;
  * results come back through a private pipe, not stdout, so prints cannot forge results;
  * results are encoded as restricted, type-tagged JSON (never pickle), and all comparison happens in
    the grader process.

  Out of scope: deliberate attacks by code running as the same OS user, such as reading the grader's
  files on disk, ptrace, or escaping the process group with `setsid`.

## 4. How results are compared

* The child encodes each return value:
  * `None`, `bool`, `int`, `float`, `str`, `complex`, `Decimal` and `Fraction` are encoded as
    values; subclasses are reduced to their base value without calling user methods;
  * numpy scalars and 0-d arrays are encoded via `.item()`;
  * **exact** `list` and `tuple` are encoded recursively.

  Anything else is "unsupported" and never compares equal: generators, `filter`/`map` objects, dicts,
  sets, namedtuples, list subclasses, ndarrays, custom objects. Results are also capped at depth 200,
  10^6 nodes and 32 MB.
* `eq` mode (all tasks except P002 and P032): a container must have exactly the expected type and
  length and is compared element by element. Scalars use plain Python `expected == got`. So 15.0 for 15,
  1/0 for True/False and numpy ints PASS, while `['bcd', False]` for `('bcd', False)`, a tuple or
  generator for a list, and 0 for None FAIL.
* `abs_tol` mode (P002): `abs(got - expected) <= 1e-6`, where got must be a number. A Decimal is
  converted to float; strings and None FAIL.
* `poly_root` mode (P032) is described with that task below.

## 5. Per task

Every input below lies inside what the statement plus the owner's answers allow. In particular,
non-positive thresholds, unbalanced parentheses, start > end, negative or duplicate values where they
are excluded, a leading '+' or exponent notation in P099, and non-ASCII digits in P124 never occur.

### P000 has_close_elements (121 tests)
Lists of 0 to 40 floats (decimal-rounded, full-precision random and integer-valued; negatives
included) with positive thresholds. Expected: some pair i<j has `abs(a-b) < threshold` in float
arithmetic. Included:
* `[]`, `[1.0]` and duplicates;
* exact boundaries (`([1.0,2.0,3.0,4.0,5.0], 1.0)` -> False, and thresholds set exactly to the
  smallest gap);
* the owner's rounding cases (`([1.0,2.0,3.0,2.9,5.0,6.0], 0.1)` -> False,
  `([0.1,0.5,1.0,1.5,2.0], 0.4)` -> False);
* generated pairs whose decimal difference equals the threshold, so the float result decides, in both
  directions (e.g. `([9.7, 20.97, 9.4], 0.3)` -> True, `([7.1, 7.3], 0.2)` -> False). 15 tests flip
  under exact-decimal arithmetic.

`<=`, Decimal or Fraction solutions therefore FAIL. A sort-and-compare-neighbours solution gives the
same answers, because float subtraction is monotone.

### P002 truncate_number (116 tests)
Positive floats only:
* the docstring cases;
* 1.0 and 1000000000.0 (expected 0.0);
* 22 values whose `str()` uses exponent notation (1e-5 down to 1e-323, including denormals);
* random values in (1e-4, 1000), (1e6, 2.9e9) and (1e-12, 1e-4); the largest is 2900000000.25.

Expected `number - int(number)`, compared within 1e-6. String-splitting solutions FAIL (IndexError on
'1e-13'), while `% 1`, `modf`, `floor` and `round(..., 10)` pass.

### P006 parse_nested_parens (88 tests)
The docstring case, `''` -> `[]` (so `[0]` FAILs), and random balanced groups: 1 to 10 groups, depth
up to 60, single spaces only, at most 300 characters. The result must be a `list`.

### P009 rolling_max (90 tests)
`[]`, singletons, monotone runs, all-negative lists, big ints, and random int lists of up to 40
elements. The result must be a `list`, not a tuple or generator. Starting the running maximum at 0
fails on negative lists.

### P022 filter_integers (82 tests)
Mixtures of int, bool, None, float (including 3.0, -2.0, 0.0, -0.0), str, bytes, list, dict, tuple,
set, complex and ints beyond 64 bits. Expected `[v for v in values if type(v) is int]`: bools and
integer-valued floats are dropped and nested ints are not extracted (owner).
`isinstance(v, int)` FAILs on `[True, False, None, 0, -10, 'test', [], {}, 3.14]` -> `[0, -10]`.

### P023 strlen (85 tests)
`''`, ASCII, whitespace and control characters, 300 characters, and 54 strings with non-ASCII text
(accented Latin as in `'àèìòùáéíóúýâêîôûãñõäëïöüÿç'` -> 26, Greek, Cyrillic, CJK, two strings with
emoji outside the BMP, one combining accent). Expected `len()`; UTF-8 byte counts FAIL.

### P032 find_zero (160 tests)
**Inputs.** Integer coefficient lists of even length 2 to 20 with |c| <= 1.9e9:
* 42 hand-picked lists:
  * the docstring's `[1, 2]`;
  * roots far from 0 or very close to it: `[-1900000000, 1]`, `[1, 1, 1, 1900000000]`,
    `[1900000000, 1, 1, 1]`;
  * lists whose listed top coefficient(s) are zero, with odd or even effective degree:
    `[-6, 1, 1, 0]`, `[4, 0, -1, 0]`, ...;
  * `[0, 0]` and eight zeros;
  * HumanEval-like small cases;
* 22 products of 3 to 7 distinct rational linear factors;
* 8 products that include an irreducible quadratic;
* 25 random small-coefficient lists;
* 48 lists with large or mixed-magnitude coefficients;
* 15 lists whose top listed coefficient is zero.

Totals: 54 polynomials have at least 2 real roots, 68 have a coefficient above 1000, 21 end in 0 and
11 have even effective degree.

**Validity filter for each polynomial.** It must be square-free (exact rational gcd), its exact Sturm
root count must equal the number of sign changes found numerically, and for **every** real root,
every double within ±4 ulps must satisfy |poly| <= 1e-5. That is a 10x margin under the 1e-4
threshold, so any method that gets *any* root to within a few ulps passes.

**Check** (owner): the returned value must be a finite real number (int, float, bool, Fraction,
Decimal or numpy real) with `abs(poly(xs, x)) <= 1e-4`, where poly is evaluated exactly like the stub
(`math.pow`; an overflow FAILs). For an all-zero list any finite real passes. A complex value FAILs.
Calling `poly` without defining it is a NameError and FAILs (owner).

**What fails.** For reference:
* HumanEval's 1e-10-tolerance bisection fails 39 of 160 (it loops forever at the root 1.9e9);
* symmetric ±2^k bracketing run to full precision fails only the 2 even-degree lists without a
  symmetric sign change;
* plain Newton from 0 fails 1 (it cycles and never converges);
* dividing by `xs[-1]` FAILs on lists ending in 0.

### P039 prime_fib (12 tests)
n = 1..12, expected
`2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073, 99194853094755497`.
Trial division up to sqrt(p) times out on n=12; Miller-Rabin or a lookup table passes.

### P052 below_threshold (98 tests)
* the docstring cases;
* `([1,8,4,10], 10)` -> False, since an element equal to t is not below;
* `[]` with t = 5, 0 and -1 -> True;
* equality and off-by-one cases, a few float elements, and random int lists of up to 40 elements.

### P063 fibfib (42 tests)
n = 0..20, 24, 30, 35, 40, 50, 63, 64, 75, 88, 99..102, plus 12 random values up to 102, with
exact-int expected values (fibfib(102) = 180396380815100901214157639). Plain exponential recursion
times out around n = 30. Memoised recursion and iteration pass; float arithmetic FAILs.

### P076 is_simple_power (151 tests)
Expected: some integer k >= 0 satisfies `n**k == x` (owner). Included:
* the docstring and HumanEval cases;
* all of the owner's edge cases: (0,0) T, (0,2) F, (1,0) T, (-1,0) F, (16,-2) T, (-2,-2) T, (-8,2) F,
  x = 1 always True, and n = ±1;
* exact powers and near-misses up to 4.72e21, such as 2**72 and 2**72+1 with bases 2, 4, 8, 16, 32
  and 64, 10**21, 3**40 and 1000000007**2;
* negative bases and values, and random pairs.

HumanEval's canonical solution FAILs ((0,0); it also loops forever for n = 0). Float-log solutions
FAIL ((125, 5)), and loops over values time out.

### P099 closest_integer (117 tests)
Expected: round half away from zero applied to `float(value)` (computed exactly: trunc, then compare
the fractional part with 0.5). Inputs:
* the docstring cases and ±x.5 ties, with and without trailing zeros;
* the owner's forms ('-6.00', '0900', '09.999', '11.', '.5', '-.27859', '-0', '000', '-000.000');
* fractional strings 10 to 40 digits long;
* three values beyond 2**53 where the float is authoritative ('39456789009000000001' ->
  39456789008999997440, '-12345678901234567891', '100000000000000000000.5');
* odd integers in [2**52, 2**53), such as '4503599627370497';
* random cases.

Below 2**53, only strings where float-based and exact-decimal rounding agree are kept, so on those
inputs both approaches give the same answer. Exact-Decimal solutions FAIL on the values beyond 2**53
(owner). Banker's `round()` FAILs on ties. `floor(f + 0.5)` FAILs on '4503599627370497', where it
returns n+1, which is a genuinely wrong answer. HumanEval's canonical solution passes. The result may be
an int or a value-equal float.

### P102 choose_num (100 tests)
Positive ints up to 1,000,001 with range widths up to about 12,000 (plus HumanEval's (33, 12354)), x > y
cases, and x == y both even and odd. Expected: the largest even number in [x, y], or -1. A loop over
values is fast enough.

### P112 reverse_delete (97 tests)
* the docstring cases;
* empty s and/or c, and everything deleted (`('', True)`);
* case sensitivity (`('Aa','a')` -> `('A', True)`) and spaces;
* random strings over small alphabets, and built palindromes with interleaved junk characters to
  delete.

The result must be a `tuple` (a list or namedtuple FAILs); the bool may be returned as 1/0.

### P123 get_odd_collatz (78 tests)
* 1 -> [1], small n, and powers of two;
* the classic long-running starting values (27, 837799, 63728127, 2**64-1);
* random values up to 10**34, including 10**34 itself.

The longest sequence has 949 steps, so recursion with one frame per step stays within the default
limit (the owner's maximum is about 961). Expected: the sorted list of the distinct odd terms,
including 1. HumanEval's canonical solution (float `n/2`) FAILs on big n; recursion with two frames per
step hits RecursionError and FAILs.

### P124 valid_date (133 tests)
Strict (owner): length 10, '-' at indices 2 and 5, ASCII digits elsewhere, month 1-12, and a day
limit of 31/30/29 by month (Feb 29 valid in every year, e.g. '02-29-2021' -> True). The year value is
not checked ('01-01-0000' -> True). The tests include all HumanEval cases and these format violations:
* one-digit parts ('04-0-2040', '2-29-2001') and short or long years;
* leading or trailing whitespace and newlines, and spaces or signs inside a field ('06- 4-2020',
  '+6-04-2020');
* wrong separators and ISO order.

Lenient `split('-')`/`int()` or `strip()` solutions FAIL, as do leap-year-aware ones (`datetime`) and
regexes using `$`, which accept a trailing newline.

### P126 is_sorted (110 tests)
Non-negative ints: `[]`, singletons, sorted lists with pairs (True) and triples (False), one adjacent
swap, and random lists of up to 40 elements. Expected: no value occurs more than twice and the list is
non-decreasing.

### P127 intersection (133 tests)
Intervals are 2-element lists with start <= end, using negative coordinates. Cases:
* touching, disjoint, nested and identical intervals;
* small prime and composite lengths;
* 15 prime lengths around 1e9 to 1.1e9 (1000000007, 999999937, ...);
* 20 large composite lengths, including products of two primes near 32,000.

Expected: length = min(ends) - max(starts), and "YES" iff the length is prime (length <= 1 -> "NO").
A linear-scan primality test times out; a sqrt-bounded one passes. Counting points (+1) or returning
lowercase FAILs.

### P128 prod_signs (95 tests)
`[]` -> exactly None (0 FAILs), zeros, negatives, ±10**18 and random int lists. Expected: the product
of the signs times the sum of magnitudes.

### P135 can_arrange (87 tests)
Distinct ints: `[]`, sorted lists, one adjacent swap, reversed and random lists of up to 40 elements.
Expected: the largest i with `arr[i] < arr[i-1]`, else -1. Returning the first such index or i-1 FAILs.
