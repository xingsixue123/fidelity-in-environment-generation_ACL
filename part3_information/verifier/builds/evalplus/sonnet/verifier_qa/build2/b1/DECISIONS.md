# Grader decisions

Deliverables: `verifier.py` (`verify(task_id, code) -> "PASS" | "FAIL"`), `_harness.py` (child side),
`tests_data.json` (precomputed tests), `DECISIONS.md`.
Development only (not needed at grading time): `gen_tests.py` (regenerates `tests_data.json`, contains the
reference implementations), `selftest.py` (about 170 correct/wrong/hostile programs run through `verify`;
`python selftest.py [Pxxx ...] [-v]`).

The owner's answers (Q1-Q32) were followed exactly; where they said "use your judgment" the choice is listed under
"Judgment calls".

## How a submission is run

* The submission text is run exactly as given: no code extraction, no imports added, no stub added. Markdown
  fences, prose, body-only code, a missing function, a missing `from typing import List` that is actually used
  (NameError at definition time) all FAIL. A program that does not use a missing name is fine.
* One child process per `verify` call (`sys.executable _harness.py`, own session/process group, stdin/stdout/stderr
  = /dev/null so prints and `input()` cannot interfere; killed with SIGKILL on the whole group at the end).
* The child compiles the source and executes it as a module named `submission`, then calls whatever callable is bound
  to the task's function name after the program ran (`strlen = len` works, last binding wins).
* The child gets only the inputs. It sends back, per input, a canonical JSON tree of the returned value over a private
  pipe; the parent compares with the precomputed expectation. Expected outputs are never in the child.
* Time limits (wall clock, enforced by the parent, hard kill, no retry): 4 s per test input (= max(4 s, 4x the
  reference time), the references take milliseconds); 8 s for interpreter start + the module-level code of the
  submission; 27 s absolute cap for one `verify` call. An exception (including RecursionError, MemoryError), a
  crash, `sys.exit`/`os._exit`, a timeout or garbage on the pipe is a FAIL.
* The first wrong answer ends the run (FAIL). PASS needs every test input right.
* Recursion limit is Python's default 1000; the harness is only 3 frames deep, so a natural recursion of about 960
  levels (get_odd_collatz) fits; the largest Collatz chain in the tests has 949 steps.

## Comparison rules (Q1)

* Scalars: plain Python `==` after canonicalisation: `15.0` equals `15`, `1`/`0` equal `True`/`False`, numpy scalars
  are converted with `.item()`. Exact-type subclasses of int/float/str are accepted by value.
* Containers must be of exactly the expected type: `list` vs `tuple` matters (P112 expects a tuple, P009, P006, P022,
  P123 expect lists); tuple, generator, `map`, `filter`, numpy array, set, dict... where a list is expected FAIL.
  Lists are compared element by element with the same rules.
* `None` must be exactly `None` (P128 on `[]`). A `str` must be a `str` ("YES"/"NO" exact, case sensitive).
* P002: |result - (number - int(number))| <= 1e-6, result must be a finite real number.
* P032: judged by residual only (see below).

## Judgment calls (owner left them open)

* Q6 `if __name__ == "__main__":` blocks are NOT run (module name is `submission`, like an import or `exec` into a
  fresh namespace). The function is what is graded; leftover self-tests / `input()` under the guard do not matter.
  Unguarded module-level code does run (an unguarded `input()` hits EOF -> FAIL, an infinite loop -> load timeout).
* Q7 Only accidental misbehaviour is defended against: expected outputs are never given to the child; the child runs
  in a fresh temp directory (`sys.path[0]` is that directory, not the grader's), RLIMIT_AS 4 GiB (memory bombs become MemoryError),
  RLIMIT_CPU 60 s, RLIMIT_FSIZE 64 MB, no core files, killpg at the end, `PYTHONHASHSEED=0`, single-threaded BLAS.
  A deliberately malicious program of the same unix user could still read files on disk; that is not defended.
* Q25 No process-count limit (RLIMIT_NPROC is per user and would hit unrelated processes); memory cap as above.
* Q26 Reproducible by construction: fixed tests, no randomness in the grader, fixed hash seed, and the child seeds
  `random` (and numpy's global RNG if numpy was imported) with a fixed value before every call. Each submission is run
  once; a program that is nondeterministic beyond that is judged on that single run.

## Per-task decisions

Test counts are in parentheses. All lists/strings are small (lists <= 40 items, strings <= 300 chars) unless stated.

* **P000 has_close_elements** (167): pair counts iff `abs(a-b) < threshold` in ordinary float arithmetic (strict).
  Includes `[]`, `[1.0]`, exact-boundary cases (`([1,2,3,4,5], 1.0)` -> False), float-rounding cases
  (`3.0-2.9 > 0.1` -> False, `([0.1,0.5,1,1.5,2], 0.4)` -> False), thresholds at/just around the minimal float gap,
  duplicates, negatives, magnitudes up to 1e10. Thresholds always positive.
* **P002 truncate_number** (105): positive floats only; expected `x - int(x)`; abs tolerance 1e-6. Includes 3.5,
  1.0, 1000000000.0, values up to ~2.9e9, and tiny floats with exponent notation in `str()` (1e-13 ... 1e-323,
  denormals, 5e-324) where the expected value is the number itself (a result of 0.0 is within tolerance).
* **P006 parse_nested_parens** (83): balanced groups separated by single spaces; the only edge case is `''` -> `[]`.
  Depths up to 150, strings up to 300 chars. Result must be a `list`.
* **P009 rolling_max** (76): `[]`, singletons, descending, negatives, big ints; result must be a `list`.
* **P022 filter_integers** (78): only elements whose type is exactly `int` are kept; `True/False`, `3.0`, floats,
  strings, None, nested lists/dicts are dropped; ints inside nested lists are not extracted. Result must be a `list`.
* **P023 strlen** (80): Python `len` (code points); many accented / CJK / emoji / control-character strings.
* **P032 find_zero** (160): integer coefficients, even-length lists of 2..20 entries, magnitudes up to 1.9e9
  (60 of the polynomials have a coefficient above 1000), ~40% with several real roots, 17 whose top coefficient(s)
  are 0 (both effective odd and effective even degree), plus `[0, 0]` and eight zeros (any finite number passes).
  PASS iff the returned value is a finite real number with `abs(poly(xs, x)) <= 1e-4` where `poly` is the stub's
  (computed by the grader, a submission that calls `poly` without defining it gets NameError -> FAIL; a root of any
  multiplicity/position is accepted). Polynomials were only kept if every sign-change root visible on a fine
  log-grid is solvable robustly (residual <= 1e-4 for all doubles within +-3 ulps of the double-precision root),
  so a correct full-precision solver is never failed by last-bit noise. A solver that stops at an absolute 1e-10
  width (the classic HumanEval solution) hangs/fails on the large-root cases, as the owner described.
* **P039 prime_fib** (12): n = 1..12 (12 -> 99194853094755497). Needs a fast primality test (4 s per input).
* **P052 below_threshold** (88): strict `<`; `[]` -> True for t = 5, 0, -1; element equal to t is not below.
* **P063 fibfib** (56): n = 0..40 and 45..102 (up to ~1e27); naive exponential recursion times out, memoised
  recursion passes.
* **P076 is_simple_power** (181): true iff `x == n**k` for an integer k >= 0 (exact integer arithmetic).
  Hence x == 1 always True; n == 0: x in {0, 1}; n == 1: only x == 1; n == -1: x in {1, -1}; negative bases
  allowed ((16,-2), (-2,-2) True, (-8,2) False); (0,0) True, (0,2) False. Values up to 4.7e21 (2**72) with
  off-by-one neighbours that defeat float logarithms.
* **P099 closest_integer** (180): expected = round-half-away-from-zero of `float(value)` computed exactly
  (`Fraction(float(value))`). Forms: trailing zeros, leading zeros, `11.`, `.5`, `-.27859`, `-0`, ties of both
  signs, near ties, long digit strings. Every string with < 2**53 magnitude was checked to give the same answer
  with exact decimal arithmetic and with float(); strings beyond 2**53 (`'39456789009000000001'` ->
  39456789008999997440, ...) follow `float()`, so exact-decimal solutions FAIL there. No `+`, exponent, whitespace.
* **P102 choose_num** (117): positive ints up to ~1,000,001, ranges up to ~12,000 (and some up to 1e6), x > y,
  x == y, parity edge cases.
* **P112 reverse_delete** (128): result must be a `tuple` `(str, bool)`; empty `s`/`c`, case-sensitive deletion,
  everything deleted -> `('', True)`, palindromes hidden behind deleted junk; strings up to 300 chars.
* **P123 get_odd_collatz** (94): n = 1..30 and many larger values up to ~1e34 (chains up to 949 steps);
  sorted `list` of the odd members including n itself and 1.
* **P124 valid_date** (214): strict `mm-dd-yyyy`: length 10, `-` at index 2 and 5, ASCII digits only; month 1..12,
  day 1..31/30/29 by month (29 for February in every year), year value unchecked (`0000` fine). One-digit parts,
  3/5-digit years, surrounding whitespace / trailing newline, `+`/space/`-` inside the number fields, wrong separators,
  empty string -> False.
* **P126 is_sorted** (97): non-decreasing and no value occurring more than twice (`[1,2,2,3,3,4]` True,
  `[1,2,2,2,3,4]` False); `[]` and singletons -> True; non-negative integers only, up to 2e9.
* **P127 intersection** (250): intervals are 2-element lists; length = min(ends) - max(starts); "YES" iff the
  length is prime (0, 1, negative = disjoint -> "NO"). Lengths up to ~1.1e9: large primes (incl. 1,000,000,007,
  1,073,741,789), squares of primes (32749**2), semiprimes, plus small random intervals and disjoint ones.
  A linear scan to n times out; trial division to sqrt(n) or Miller-Rabin passes.
* **P128 prod_signs** (84): `[]` must return exactly `None`; a 0 anywhere gives 0; values up to 2e9.
* **P135 can_arrange** (93): distinct integers (incl. negatives, up to 2e9), `[]` and singletons -> -1; answer is
  the largest index i >= 1 with `arr[i] < arr[i-1]`.

## Known limitations / risks

* The test inputs are my own (the originals were not available); they follow the distributions given by the owner.
* A solution that is correct but takes close to 4 s on one input can flip between PASS and FAIL under host load
  (the owner asked for no retries).
* numpy was not available in the development environment, so the numpy code paths (scalar conversion, RNG seeding,
  import under RLIMIT_AS) were reviewed but not executed. They are guarded and degrade to FAIL/no-op.
