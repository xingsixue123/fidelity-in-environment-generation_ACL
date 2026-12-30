# DECISIONS

Deliverable: `verifier.py` (self-contained, standard library only, no data files) with
`verify(task_id, code) -> "PASS" | "FAIL"`. `verify_detailed(task_id, code)` returns `(verdict, reason)` for debugging.
`selftest/` holds my own correct/wrong/adversarial submissions (`python selftest/run_selftest.py`).
The task owner's answers (Q1–Q24) are followed exactly; they are marked "owner" below.

## How a submission is run and judged (all tasks)

* **Reference + tests live only in `verifier.py`.** Each task has a reference implementation and a deterministic
  generator (fixed `random.Random` seeds, 80–4300 inputs per task). No test file exists on disk, and the expected values
  are never sent to the submission.
* **Separate process.** The code is compiled and exec'd *exactly as given* (owner Q12: no import injection, no fence
  stripping, so `List` without an import or ``` fences FAIL) in `sys.executable -B -c <runner>`, as module name
  `submission` (so an `if __name__ == "__main__":` block is not run). The target function is called positionally,
  once per input, with a fresh copy of the input each time. The process gets stdin/stdout/stderr = `/dev/null`, a
  private temp cwd, `RLIMIT_AS` 4 GiB, `RLIMIT_CPU`, `RLIMIT_FSIZE`, single-threaded BLAS env vars, and its own
  session; the whole process group is SIGKILLed at the end, and the temp dir is removed.
* **Results come back over a private pipe** (not stdout) as tagged JSON; stray prints, stderr output and large prints
  are harmless (tested).
* **Comparison happens in the grader process.** The child flattens each return value to builtin data using the base
  classes' methods (`int.__index__`, `float.__float__`, `str.__str__`, `list.__iter__`, `dict.items`), so
  subclasses with a rigged `__eq__`/`__iter__` cannot influence the verdict. numpy scalars (via `.item()`),
  `Fraction` and `Decimal` are also accepted. Anything else (sets, generators, custom objects, `None` where a
  bool is expected, arrays, ...) is a FAIL. The parent then compares with plain `==` (owner Q3): `1`/`0` for
  `True`/`False`, `55.0` for `55`, a `Counter`/`defaultdict` for a dict, `numpy.int64` for an int pass; a list for a
  tuple, `None` for `False`, a string for a list fail. If the **expected value is a float**, `|got - expected| <= 1e-6`
  is also accepted (median, max_element on floats).
* **Time (owner Q4).** Per input `max(4 s, 4 x reference time)` (the references take microseconds, so 4 s; capped at
  8 s). Measured in the child around the call, plus a parent-side watchdog (limit + 1 s) that kills hung or
  exception-swallowing code. Python start-up + executing the submission's top level: at most 10 s. The whole test
  phase: at most 20 s. So a verify call takes ~0.1–1.5 s for a correct solution and at most ~31 s in the worst case
  (typical hang: 5 s). Slow tests are placed first (large n for fib, huge |a| for iscube, 300+ char strings for
  is_nested) so slow solutions fail fast.
* **First failure ends the run** with FAIL: a wrong answer, an exception (`BaseException`, incl. `SystemExit`,
  `RecursionError`, `MemoryError`), a timeout, a missing/non-callable function, a syntax error, a crash/early exit
  (`sys.exit`, `os._exit`), unsupported return type, or a result that exceeds the size cap (64 MB).
* **Mutation of the input list** (e.g. `l.sort()`) is allowed; each call gets a fresh copy. Global state/memoisation
  across calls is allowed.
* **Adversarial submissions (owner Q13: my judgment).** Blocked: custom `__eq__`/subclass tricks, prints/stderr noise,
  `exit()`/`os._exit`, infinite loops (including loops that swallow exceptions), memory bombs, reading `input()`,
  reading hidden test data (none exists; expected values are only in the grader's memory) and forging a "pass"
  (the child only reports raw return values; the grader decides). Not defended: a submission that deliberately
  reads `verifier.py` (the reference solutions are in it) or signals the grader process; that is out of scope
  for model-written solutions to a coding task.
* Invalid grader arguments (unknown task id, non-string code other than bytes) -> FAIL; `verify` never raises.

## Per-task decisions

For every task the inputs satisfy the statement and the owner's description of the tested inputs; expected values come
from the reference implementation (checked against brute force / `eval` where applicable and against all statement
examples that are correct).

* **P015 string_sequence** — expected `' '.join(map(str, range(n+1)))`. n = 0..30, boundaries (99/100/101, 255/256,
  999/1000/1001, ...), random up to 200000, and 100000, 500000, 1000000. n is never negative (owner Q21). `'0'` for n=0.
* **P019 sort_numbers** — sort words by numeric value; repeats kept; `''` -> `''` (owner Q14). Words always separated
  by single spaces, never leading/trailing. 280 inputs: singles, pairs, permutations, repeated words, random with
  repeats, a few 150–400-word inputs.
* **P028 concatenate** — `''.join`. `[]`, `['']`, strings containing spaces/newlines/punctuation/non-ASCII, lists up
  to 100000 items. (No owner answer; any list of str is valid.)
* **P035 max_element** — `max(l)`. Non-empty lists only (owner Q22): int lists (incl. all-negative, singletons, values
  beyond 64 bits), about 240 all-float lists, about 30 mixed int/float lists, 5 lists of 20000 items. Floats are spaced
  >= 1e-4 apart so the 1e-6 tolerance cannot hide a wrong element. Strings never tested.
* **P043 pairs_sum_to_zero** — "distinct" = different positions (owner Q5): `[0,0]` True, `[1,3,5,0]` False, `[5]`
  False. Also `[]` -> False (the statement allows a list; no pair exists). Lists of 2–40 elements built to be True or
  False in a controlled way (one zero, two zeros, inserted x/-x pair, equal-sign duplicates, distinct |values| with
  random signs), plus four lists of 1500 items (worst case for the quadratic solution, which stays well under 1 s).
* **P047 median** — true median (middle element for odd length, mean of the two middle elements for even length,
  exact, so floor/lower/upper median FAIL). **The docstring example `median([-10, 4, 6, 1000, 10, 20]) -> 15.0` is wrong
  (the median is 8.0, as the owner's Q15 also implies); I grade against the true median, so a solution that
  special-cases 15.0 FAILS.** Result type is irrelevant (`3.0` for `3`, `8` for `8.0` pass); float expected values use the 1e-6
  tolerance. Lists are never empty; 470 inputs: about 260 int lists, about 180 float lists, mixed lists, lists up to 2001
  items. Ints are at most 10^12 in magnitude (a float result for an odd-length list must be exact).
* **P053 add** — `x + y`; ints (incl. beyond 64 bits, up to ~10^29, exact), negatives, and bools
  (`add(True, True) == 2`). Floats never passed (owner Q23).
* **P055 fib** — fib(0)=0, fib(1)=1, n = 0..86 (exact, up to 420196140727489673) plus `False`/`True` (owner Q6, Q16).
  Naive recursion times out, float Binet is wrong from n≈71. Tested from n = 86 downwards.
* **P064 vowels_count** — vowels `aeiouAEIOU`, plus 1 if the *last character* is `y`/`Y`. `''` -> 0 (owner Q17). Only
  ASCII letters otherwise, 600 inputs (many ending in y/Y, y in the middle, all-vowel, all-consonant, single letters).
* **P075 is_multiply_prime** — true iff the number of prime factors counted with multiplicity is exactly 3 (owner Q7:
  8, 12, 18, 20, 45, 98, 99 are True); all integers -102..99 are tested, and 0/negatives/1 are False (owner Q18).
  Nothing >= 100.
* **P077 iscube** — exact integer test (negative cubes True, 0 True). 845 inputs: every integer in -130..130,
  k^3 and k^3±1 for k <= 100, many cubes and near-cubes (k^3±1, ±2, ±k) up to |a| < 10^26 (max 26 digits), random
  non-cubes with 17–26 digits; about half are negative (430). Linear scans time out; float cube root + exact check
  (rounded) passes; pure float-tolerance tests ("close to an integer") fail on the near-cubes.
* **P095 check_dict_case** — Python `islower()`/`isupper()` per string key (owner Q9): empty dict False; any key
  without a cased letter (`'1'`, `'2019'`, `''`, `'_'`) makes the result False; digits/underscores/symbols in a key
  are ignored for the case; title/mixed-case keys False; a non-string key (the statement's `8` example, 4 inputs) False.
* **P107 even_odd_palindrome** — counts palindromes in 1..n **inclusive** (matches both statement examples), returned
  as a tuple `(even, odd)` (owner Q3: a list FAILS). All n = 1..1000.
* **P111 histogram** — tokens by whitespace, empty tokens ignored, letters with the maximal count (all ties),
  `''` -> `{}` (owner Q24). Inputs mostly contain double spaces and leading/trailing spaces; space-only strings are never
  tested. Up to 3000 tokens.
* **P116 sort_array** — the *rule*, not the contradictory examples (owner Q1, Q10): key = (number of `1` digits in
  `bin(abs(x))`, x). `[1,5,2,3,4] -> [1,2,4,3,5]`, `[1,0,2,3,4] -> [0,1,2,4,3]`, and the only negative input is
  `[-2,-3,-4,-5,-6] -> [-4,-2,-6,-5,-3]` (two's-complement counting fails). Other inputs: non-negative lists of 0–40
  items, ranges up to 2^40, sorted/reversed lists, `[]`, three lists of 3000 items. A list is required (tuple/None FAIL).
* **P121 solution** — sum of odd elements at even (0-based) indices. Non-empty lists; negative odd values included
  (so `x % 2 == 1` and `x & 1` both work, but "x > 0" does not).
* **P125 split_words** — if the text contains any whitespace -> `txt.split()` (spaces and newlines; runs collapse, no
  empty strings; owner Q11); elif it contains `,` -> `txt.split(',')`; else the count of lowercase letters with odd
  alphabet index (b, d, f, ...; `''` -> 0). Whitespace takes priority over commas ("Hello, world" ->
  `['Hello,', 'world']`). Not tested (owner Q11, Q19, and my choice): tabs and carriage returns, comma-separated text with
  empty pieces, and whitespace-only text (`[]` vs `['']` is ambiguous). Text with newlines but no space is tested
  (8 inputs) because the owner says any whitespace counts. ~610 inputs.
* **P131 digits** — product of the odd digits, 0 if there are none. Positive integers only (1..300, many random with
  2–30 digits, all-even, all-odd, repdigits); n >= 1.
* **P132 is_nested** — contiguous reading (owner Q2, Q20): True iff some contiguous substring is a balanced bracket
  sequence with nesting depth >= 2 (so `'[][]]'`, `'[][][]'`, `'[[][]['` are False). The reference is a linear stack
  algorithm that I cross-checked against the quadratic brute force on all strings up to length 14 plus 3000 random
  ones. Inputs: all 4095 strings up to length 11, the statement examples, 150 random/constructed strings of length
  12–300, and 54 of length 301–469 (max 469) mixing guaranteed-False strings (flat pairs with unmatched brackets), their
  one-edit True variants (a nesting hidden at the very end or start) and random strings. Subsequence enumeration times
  out; the "canonical" subsequence solution fails.
* **P160 do_algebra** — expected value is Python's own evaluation of the expression (the reference uses the `ast`
  parser, so precedence and right-associative `**` are Python's). Operands are non-negative; no input divides by zero
  or has an intermediate result above 3000 bits (rejected at generation). 700 inputs: the statement example, all
  single-operator pairs of operands 0..7, `**` chains, mixed precedence, large operands (up to 10^20, exact
  integer arithmetic, so `/` and float evaluation fail), 1–10 operators. A submission may use `eval`.

## Judgment calls where the statement/owner is silent

* `[]` is graded for P028 (statement), P043, P116 (answer is unambiguous); not for P035/P047/P121 (non-empty).
* Statement example errors: P047's 15.0 (see above) and P116's examples (owner Q1) are ignored in favor of the text/owner rules.
* No normalisation of the submission (owner Q12); `if __name__ == "__main__"` blocks do not run.
* A submission is judged on the whole suite: a single wrong, slow, or crashing input gives FAIL.
