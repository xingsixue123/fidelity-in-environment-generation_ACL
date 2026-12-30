# DECISIONS

Grader: `verifier.py` -> `verify(task_id, code) -> "PASS" | "FAIL"`.
Data files: none (all test inputs are generated deterministically inside `verifier.py`; expected values come from
trusted reference implementations in the same file, hand-checked against the docstrings and the 60 graded examples).

## How a submission is run (all tasks)

* The code is written to a temp file and executed by a child `sys.executable -I verifier.py --child ...` in its own
  session / temp working directory. stdin/stdout/stderr are redirected to /dev/null, the verdict goes through a result file.
* The source is `exec`'d **as is** in a fresh namespace (`__name__ == "submission"`, so `if __name__ == "__main__"` blocks
  do not run). Nothing is pre-injected (no `List`, no `typing`): a missing import, stray text such as a leading `python`
  line or markdown fences, a syntax error, a top-level exception/`sys.exit`, or a missing function => FAIL
  (the examples show the reference grader does exactly this, e.g. `NameError: name 'List' is not defined`).
* The function is looked up by the name in the task statement (`string_sequence`, ..., `do_algebra`).
  Test calls are executed in a fixed order, each with a **fresh deep copy** of the arguments (mutating the input is harmless).
* **Time limits**: 4.0 s per call (same limit the reference grader reports in the examples), 6 s for executing the top
  level, ~21 s total test time inside the child, 27 s hard wall-clock kill of the whole process group.
  A call that exceeds its limit, raises (any exception, `RecursionError`, `MemoryError`, `SystemExit`...), or returns a wrong
  value => FAIL immediately (first failure ends the run). Memory is capped (RLIMIT_AS 6 GiB), so memory bombs fail.
  Heavy/"killer" cases (e.g. fib(66), 40 ascending numbers for max_element) are run first so that exponential solutions fail fast.
* **Comparison** (`_same`): Python `==` semantics, with these refinements: str must be str; list/tuple/dict must be the same
  container type (a list is not accepted for a tuple, e.g. P107) and are compared element-wise recursively; bool/int/float
  results are interchangeable when numerically equal (`3.0 == 3`, `True == 1`); when the expected value is a float
  (P047 even length) `math.isclose(rel_tol=1e-9, abs_tol=1e-6)` is used; numpy scalars are unwrapped; arbitrary objects with a
  custom `__eq__` never match. `None` (missing `return`) never matches.
* Inputs that the statement does not allow are *not* tested, with the few exceptions listed below, where the example
  verdicts of the reference grader show that it does test them.

## Per task

Evidence ("ex.") refers to the graded examples; everything not marked as evidence is my reading of the statement.

* **P015 string_sequence(n)**: n >= 0, `' '.join(str(i) for i in range(n+1))`; n = 0..30, 49, 50, 99, 100, 101, 250, 500
  (n <= 500 so that a correct linear recursion is not killed by the recursion limit). No negative n.
* **P019 sort_numbers**: well-formed inputs only (words zero..nine separated by single spaces, no leading/trailing/double
  spaces), including `''` (-> `''`), duplicates (ex.: dropping duplicates fails), full reversed list, random multisets.
  Output must be the exact string. Both `split()` and `split(' ')`-with-empty-guard solutions pass.
* **P028 concatenate**: lists of strings incl. empty list, empty strings, unicode, whitespace, 1000 strings. A missing
  `from typing import List` fails at load (ex.).
* **P035 max_element**: non-empty lists of ints (plus two float lists); all-negative lists (ex.: `max = 0` init fails),
  lists up to 200 elements, and ascending lists of 33/40 elements (ex.: the exponential recursion times out). Linear recursion passes.
* **P043 pairs_sum_to_zero**: lists of ints, `[]`, `[0]`, `[0, 0]` -> True (two *distinct elements*, not distinct values; ex.),
  duplicates, long lists. **Also the empty string `''` -> False** (ex.: the reference grader fails an in-place `l.sort()`
  solution on `pairs_sum_to_zero('')` although it is correct for lists; I reproduce this).
* **P047 median**: lists of numbers, non-empty; even length -> mean of the two middle values as float. The docstring example
  `15.0` is wrong; the expected value is the true median 8.0 (ex.). Odd length returns the middle element (3 or 3.0 both accepted).
* **P053 add**: ints (negative, zero, huge up to 1e18).
* **P055 fib**: n = 0..66, **fib(0) = 0** (ex.: raising `ValueError` for 0 fails), fib(1)=fib(2)=1. n <= 66 keeps Binet/float
  solutions valid and exponential recursion times out (ex.: fib(63) with the 4 s limit).
* **P064 vowels_count**: strings of ASCII letters only (no punctuation/digits/non-ASCII), including `''` -> 0 (ex.: `s[-1]` IndexError
  fails), case-insensitive; `y`/`Y` counts only as the *last* character (ex.: `'why'` -> 1).
* **P075 is_multiply_prime**: product of exactly three primes counted with multiplicity (Omega(a) == 3). Tested on every integer in
  -100..99 (**negative numbers, 0 and 1 -> False**; ex.: `-98` must be False), plus the 97-smooth numbers 100..1100
  (105, 125, 126, 729, 891, 1001, ... are in the original HumanEval tests even though the statement says a < 100).
  Numbers >= 100 with a prime factor > 97 are deliberately *not* tested (ambiguous: statement says a < 100).
* **P077 iscube**: all ints -130..130, +-k^3 and neighbours for k up to ~1e9 (a up to ~1e27), 2^60, 10^24, and the two big
  non-cubes of the examples (987654321, 99999999999999999999999999). Linear scans time out (ex.), float cube roots are
  accepted as long as they are exact for these sizes. Negative cubes are cubes.
* **P095 check_dict_case**: True iff the dict is non-empty and all keys are `str` and all `k.islower()` or all `k.isupper()`.
  So a digit-only string key like `'5'` is neither lower nor upper => False (ex.: `{'p','5','a'}` must be False and the
  `k == k.lower()` solution fails); every key is checked, not only the first two (ex.: `{'p','A','B'}` -> False). Empty -> False.
  Keys with letters+digits mixed are not tested (ambiguous).
* **P107 even_odd_palindrome**: n = 1..60 and selected values up to 1000 (inclusive range 1..n, statement's note 1 <= n <= 1000);
  must return a **tuple** `(even, odd)` where parity is that of the number itself (ex.: 123 -> (8, 13); digit-count parity fails).
* **P111 histogram**: space-separated single lowercase letters, single spaces, `''` -> `{}`; all letters with the maximum count
  are returned with that count (ex.). Inputs with multi-character tokens, multiple/leading/trailing spaces are not tested.
* **P116 sort_array**: sort by number of ones in binary, ties by value. **Negative numbers are tested** (ex.: the reference expects
  `[-4, -2, -6, -5, -3]` for `[-2,-3,-4,-5,-6]`, i.e. popcount of the absolute value, then value, exactly `sorted(sorted(a), key=lambda x: bin(x)[2:].count('1'))`;
  the docstring's `[-6,-5,-4,-3,-2]` and `[1,2,3,4,5]` examples are wrong and are *not* used; an infinite loop on negatives is a FAIL).
  Also `[]`, duplicates, zeros, values up to 1e6.
* **P121 solution**: sum of odd elements at even (0-based) indices; non-empty lists of ints incl. negatives and zeros.
  The empty list is not tested (statement: non-empty).
* **P125 split_words**: a space in the text -> `txt.split()` (whitespace runs collapse, leading/trailing spaces ignored; ex.: a double
  space must not create an empty word); else a comma -> split on commas; else count of lowercase ASCII letters with odd alphabet index
  (a=0): b d f h j l n p r t v x z (uppercase, digits, punctuation are not counted); `''` -> 0. Not tested because ambiguous:
  empty fields in the comma branch (leading/trailing/consecutive commas), tabs/newlines, non-ASCII.
* **P131 digits**: positive n; product of odd digits, 0 if all digits are even (ex.: 2468 -> 0). n = 0 is not tested.
* **P132 is_nested**: **not** the "exists a subsequence `[[]]`" reading and not the original HumanEval canonical solution.
  The example verdicts show the reference expects `is_nested('[][][]') == False`. I use: match brackets with a stack (unmatched
  `]` and unmatched `[` are ignored) and return True iff some matched pair encloses another matched pair. This agrees with every docstring
  example and with the original HumanEval tests (`'[[]'`, `'[]]'`, `'[][][[]]'`, ...). Tested: all 2^1..2^10 bracket strings, `''`, random strings up to length 40.
* **P160 do_algebra**: the value Python's `eval` gives for `a0 op0 a1 op1 ...` (usual precedence, `**` right-associative, `//` floor
  division); expected values from `eval` of the built string. Non-negative operands, valid lengths, no division by zero,
  exponent chains kept small. Inputs are copies, so a submission may mutate its lists.

## Sanity checks I ran

* All 60 graded example submissions get exactly the reference verdict (`selftest/run_examples.py`).
* 138 hand-written correct/incorrect variants (`selftest/subs.py`, `selftest/run_subs.py`) and 30 robustness cases
  (infinite loops, swallowed timeouts, `sys.exit`, `os._exit`, `input()`, memory bomb, segfault, print floods, lingering threads/subprocesses,
  `__main__` guards) (`selftest/run_robust.py`) behave as intended; typical wall time is 0.1 s, worst case ~4-10 s (one hung call / hung top level), hard cap 27 s.
* The reference implementations were cross-checked against brute-force definitions (`selftest/check_refs.py`).
