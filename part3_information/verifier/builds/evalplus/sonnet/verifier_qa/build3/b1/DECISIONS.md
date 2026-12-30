# DECISIONS

Deliverables: `verifier.py` (`verify(task_id, code) -> "PASS" | "FAIL"`), `tests.json` (pre-generated inputs and
expected outputs, loaded by the verifier), `build_tests.py` + `zero_tools.py` (offline generator of `tests.json`,
deterministic, also used as an automatic fallback if `tests.json` is unreadable), `selftest/` (166 correct / wrong
programs and a runner: `python3 selftest/run_selftest.py`, currently 0 mismatches), this file.

The owner's answers (Q1-Q32) were followed literally; where they were silent the choice is marked **(judgment)**.

## How a submission is run (all tasks)

* The submission text is used **exactly as given**: no code extraction (markdown fences / prose are a syntax error ->
  FAIL), no added imports (a missing `from typing import List` or `import math` that the code actually uses -> NameError
  -> FAIL), no body-only completions (the program itself must define the function). A single leading BOM is
  stripped (it is not part of the program text); CRLF is fine.
* One child process per `verify` call (`sys.executable`, `-P` on >= 3.11 so no script dir on `sys.path`), new session /
  process group, scratch cwd that is deleted afterwards, fixed `PYTHONHASHSEED=0`, BLAS thread env set to 1,
  stdin/stdout/stderr -> /dev/null for the submission (printing is harmless), rlimits: address space 3 GiB, file size
  64 MiB, CPU 45 s, no core dumps **(judgment)**. The whole process group is SIGKILLed at the end.
* The program is compiled and exec'd with `__name__ == "submission"`; afterwards whatever is bound to the task's function
  name is called (any callable: `strlen = len` works, last binding wins). **(judgment, Q6)** The
  `if __name__ == "__main__":` block is therefore *not* executed: leftover self-tests / `input()` there do not decide
  the verdict, because they are not part of the function. A function defined *only* inside such a guard is missing -> FAIL.
  Unguarded top-level `input()`, `sys.exit()`, infinite loops, exceptions -> FAIL.
* Inputs are fresh deep copies for each call (mutating the argument is allowed, only the return value counts, Q24).
* Time (Q8): every input has its own wall-clock limit of **4 s** (= max(4 s, 4x reference), the reference needs ms),
  measured by the parent from the moment the child reports "start i"; the child also reports its own call time.
  Exceeding it on any input -> FAIL, **no retry**. Extra caps that the owner did not define **(judgment)**: 10 s for
  interpreter start + the program's top level, 27 s for the whole call (README: about 30 s). A correct solution needs
  well under 1 s in total.
* Any exception (incl. `RecursionError`, `MemoryError`, `SystemExit`), crash, missing/non-callable name -> FAIL (Q25).
  The default recursion limit (1000) is kept and the harness is only ~3 frames deep, so a natural recursive Collatz of
  961 steps passes while deeper recursion fails.
* Only inputs are sent to the child; **expected outputs never enter the child process**. The child returns a
  type-tagged normal form of each result over a private pipe and the parent compares. **(judgment, Q7)** Defence is
  against accidental misbehaviour (loops, prints, crashes, closing std streams, memory/disk bombs, stray children);
  a deliberately hostile submission that hunts for the grader's files or forges pipe messages is not fully
  preventable inside one user account and is not a goal.
* **(judgment, Q26)** Verdicts are reproducible: fixed test data, fixed hash seed, one run, no retries, no randomness in
  the grader. A nondeterministic submission is simply judged on the run it gets.
* Result comparison (Q1): scalars by value (ints/floats/bools/numpy scalars/`Fraction`/`Decimal` are converted to an
  exact rational, so `15.0 == 15`, `1 == True`, `numpy.int64(5) == 5`), strings exactly, `None` only equals `None`,
  containers by exact kind (`list` vs `tuple`; subclasses of list/tuple count as list/tuple; generators, arrays, sets,
  dicts, complex, NaN/inf, bytes never match). Elements inside containers are compared the same way.

## Per task (number of test inputs in brackets)

* **P000 has_close_elements** [254] - pair counts only if `abs(a-b) < threshold` in plain float arithmetic (Q10):
  exact-boundary cases (threshold == |a-b|, and its float neighbours), `3.0-2.9` / `0.5-0.1` rounding cases, `[]`,
  `[1.0]`, duplicates, lists up to 40; thresholds always > 0. `<=`, Decimal/Fraction comparisons FAIL.
* **P002 truncate_number** [84] - passes if within **1e-6 absolute** of `x - int(x)` (Q11); positive floats only:
  3.5, 1.0, 1e9, values up to ~2.9e9, tiny exponent-notation floats 1e-13 ... 1e-100, 2.2e-308, 5e-324, 1e-323 (expected =
  the number itself, Q12/Q28). Result must be numeric (a tuple/str/NaN FAILs).
* **P006 parse_nested_parens** [101] - list of max depths; `""` -> `[]` (not `[0]`); groups are balanced, separated by
  single spaces, up to 100 levels deep, strings <= ~300 chars (Q13). Tuple instead of list FAILs.
* **P009 rolling_max** [87] - list required (tuple/generator FAIL); `[]`, 1 element, negatives, big ints, lists <= 40.
* **P022 filter_integers** [96] - only elements of exact `type(v) is int`: `True/False`, `3.0`, floats, numpy ints are
  dropped; nested lists are not flattened (Q2). Includes the docs example `[True, False, None, 0, -10, 'test', [], {}, 3.14] -> [0, -10]`.
* **P023 strlen** [83] - `len()` in code points (Q29): accents, combining marks, emoji, CJK, NUL, strings up to 1000 chars.
  Any int-valued number (also float/numpy/bool-like) passes by value.
* **P032 find_zero** [138] - verdict = finite real `x` with `abs(poly(xs, x)) <= 1e-4`, `poly` exactly as in the stub
  (math.pow), computed by the grader (Q14-Q16); the submission must define any helper it uses itself. Inputs: integer
  coefficient lists, even length 2..20, max |coef| <= 2e9 (46 of 138 above 1000, 14 above 1e6), about half with several
  real roots, 26 ending in 0 (top coefficient zero, even degree), constant term 0, and `[0,0]` / eight zeros (any
  finite number passes, Q17). Float coefficients are never used. Fairness filter done offline with exact rational
  Sturm root isolation (`zero_tools.py`): every polynomial is square-free, and **every** real root r must satisfy
  |poly| <= 1e-4 on r +- 3 ulps and the float evaluation noise at r must be < 3e-5, so any root and any evaluation
  scheme (Horner or pow) that is correct to a few ulps passes; padded (top coefficient 0) polynomials additionally
  must be solvable by the usual "double [-1, 1] until sign change" bracket search. Two triple-root cases are added
  by hand. Consequence (as the owner stated): a bisection that stops at an interval of 1e-10 fails on large
  coefficients (11 cases wrong, 2 hang on roots ~1e9), solutions assuming odd degree fail on the padded cases.
* **P039 prime_fib** [12] - n = 1..12 (12 -> 99194853094755497); needs a fast primality test (trial division to sqrt(p)
  needs ~6-11 s for n=12 -> over 4 s -> FAIL).
* **P052 below_threshold** [95] - strict `<` (element == t is not below), `[]` -> True (t = 5, 0, -1), negatives, big ints.
* **P063 fibfib** [103] - every n in 0..102 (n=0, 1 included); plain exponential recursion times out (heavy n first),
  memoised recursion passes.
* **P076 is_simple_power** [190] - exists integer k >= 0 with `n**k == x`: `x == 1` always True; `(0,0) T`, `(0,2) F`,
  `(1,0) T`, `(-1,0) F`, `(16,-2) T`, `(-2,-2) T`, `(-8,2) F`, `(3,1) F`, `(0,1) F`, n = +-1, 0, negative bases/x,
  values up to 4.7e21 (powers of 2, 3, 5, 6, 7, 10, +-1 neighbours, `(125,5)`): needs exact integer arithmetic.
* **P099 closest_integer** [156] - expected = round-half-away-from-zero of `float(value)` (Q32), so on the few inputs
  beyond 2**53 (e.g. `'39456789009000000001' -> 39456789008999997440`, `'1'+'0'*30`) exact Decimal arithmetic FAILS and
  float-based code passes; inputs where exact and float answers differ below 2**53 were removed from the set.
  Forms: trailing zeros, leading zeros, `'11.'`, `'.5'`, `'-.27859'`, `'-0'`, long digit strings, x.5 ties of both signs.
  No `+`, exponent or whitespace forms (Q21). `round()` (banker's) FAILS; returning `15.0` passes.
* **P102 choose_num** [116] - largest even in [x, y] else -1; x > y -> -1; x == y odd/even; values up to 1,000,001, ranges <= 12,000.
* **P112 reverse_delete** [133] - must return a **tuple** `(str, bool)` (a list FAILs); `True/1` both ok; case-sensitive,
  empty `s`/`c`, results that are empty (palindrome -> True), palindromes with junk inserted, strings up to 300 chars.
* **P123 get_odd_collatz** [102] - sorted list of the odd values (including 1) of the Collatz sequence; n = 1..39, classic
  long runs (27, 97, 871, 837799, 63728127 = 949 steps), and ~1e34-size numbers incl. `10**34 - 1` (exactly 961 steps,
  the deepest case) - an iterative or naturally recursive solution passes, a sloppy `n/2` (floats) fails.
* **P124 valid_date** [203] - strict `mm-dd-yyyy` (Q3): length 10, `-` at positions 3 and 6, ASCII digits, 2/2/4 digits;
  month 1..12, day 1..31/30/29 by month, 02-29 valid in every year, year value unchecked (`0000` is fine). One-digit
  parts, short/long years, surrounding whitespace/newline, other separators, `''` -> False. Only strings are used.
* **P126 is_sorted** [118] - (not covered by the owner's answers; follows the statement and the usual reference)
  non-decreasing **and** no value occurring more than twice; `[]` -> True; non-negative ints only; `[1,2,2,3,3,4] T`,
  `[1,2,2,2,3,4] F`, `[1,1,1] F`.
* **P127 intersection** [184] - intervals are 2-element **lists**; length = `min(ends) - max(starts)` (so `(1,3),(2,4)` has
  length 1), "YES" iff the length is prime (>= 2), else "NO" (also for disjoint intervals); exact strings. Lengths up to
  1,100,099,998 incl. large primes (1000000007, 1073741827, ~1.1e9) and prime squares: a primality test bounded by sqrt
  is needed, a linear scan times out.
* **P128 prod_signs** [104] - sum of |x| times product of signs, 0 if any zero; `[]` must return exactly `None`
  (0 / False / [] FAIL); ints up to 1e12.
* **P135 can_arrange** [101] - largest index i >= 1 with `arr[i] < arr[i-1]`, else -1 (also for `[]` and 1 element);
  distinct values only (no duplicates tested), negatives, lists <= 40, values up to 1e9.

## Limits of this work

* Only Python 3.10 and no numpy were available offline here; the grader is written to run unchanged on 3.12 (the only
  version-dependent bit is the `-P` flag, used only when `sys.version_info >= (3, 11)`), and numpy scalars are handled
  through `sys.modules['numpy']` (`.item()`); that path was tested with a stub `numpy` module only.
* The test inputs are my own (seeded) generation following the owner's descriptions, not the owner's actual set.
