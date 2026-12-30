# DECISIONS — hidden grader for P015 … P160

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"` (never raises; any internal problem gives "FAIL").
`python verifier.py P053 some_file.py` prints `(verdict, reason)` for debugging.

## How a submission is run

* The submission is written to a temp dir and executed by a fresh `sys.executable -I` subprocess (own session,
  cwd = temp dir, stdin/stdout/stderr -> /dev/null, 4 GiB address-space limit, CPU / file-size rlimits, BLAS thread
  count 1). Nothing is ever `exec`-ed in the grader process.
* The source is compiled and executed **as is** in an empty namespace with `__name__ = "submission"`; nothing is
  pre-imported. So a missing `from typing import List`, a stray first line such as `python`, a markdown fence,
  a syntax error, an exception at import time, or a missing function all mean FAIL. The reference grader does the
  same (examples P015/P028 fail with `NameError`, P047 with a missing function). `if __name__ == "__main__":` blocks
  do not run.
* Test cases and expected values are produced by trusted oracles in the parent (deterministic, fixed seeds, pickled
  to the child). Arguments are deep-copied for each call, so mutating the input does not matter.
* **Per call limit 4.0 s** (the reference grader reports 4.0 s), implemented with `setitimer`; a call that raises,
  times out, or returns a wrong value ends the run immediately with FAIL (first failure wins). Module top level
  gets 6 s. Hard wall-clock cap for the whole child: 22 s (backstop for submissions that swallow the timeout
  exception with a bare `except:`); a normal PASS takes ~0.1 s, a failing run at most about 5 s.
* Recursion limit is the Python default (no help for deeply recursive submissions).

## Comparison rules (`same()` in the child)

Closest to `==` as used by HumanEval(+) harnesses, but with the container type checked:

* expected `bool` -> submission must return a bool (or numpy bool, or the int 0/1);
* expected `int` -> any real number (int, float, numpy scalar) that is `==`; a `bool` is rejected;
* expected `float` -> real number within 1e-9 (relative/absolute) — only the median uses it;
* `str` -> exactly `str`; `list` / `tuple` -> exactly that container type (so `even_odd_palindrome` must return a
  tuple, a list is wrong), compared element-wise with the same rules; `dict` -> exactly `dict`, same keys, same values
  (order irrelevant). `None`, wrong container, numpy arrays, odd objects with a lying `__eq__` -> FAIL.
* Output printed to stdout is ignored (only the return value counts).

## Where the reference grader deviates from the docstring (inferred from `examples/`) — and what I did

Reference verdicts of all 60 example submissions are reproduced (`tests/run_examples.py`: 60/60).

| task | decision / evidence |
|---|---|
| P047 median | Docstring says `median([-10,4,6,1000,10,20]) == 15.0`, the reference expects `8.0` (true median). I use the true median: middle element for odd length (int), mean of the two middle ones for even length (float). |
| P116 sort_array | Docstring examples are wrong (`[1,5,2,3,4] -> [1,2,3,4,5]`; negatives sorted by value). Reference expects `[1,2,4,3,5]` and `[-4,-2,-6,-5,-3]` for `[-2,-3,-4,-5,-6]`, i.e. oracle `sorted(sorted(arr), key=lambda x: bin(x)[2:].count('1'))` = popcount of `abs(x)`, ties by value. Negatives, zeros, duplicates and `[]` are tested; hand-written loops `while n: n//=2` hang on negatives -> FAIL (as in the reference). |
| P132 is_nested | The docstring says "valid *subsequence*", but the reference rejects the literal subsequence-`[[]]` submission on `'[][][]'` (expected `False`). So "nested" = bracket **matching** (stack, unmatched `]` ignored): True iff some matched pair encloses another matched pair (equivalently: the string contains `[[` before a later `]]`). All docstring examples agree; checked by brute force that this equals the "contiguous balanced block of depth >= 2" reading for all strings up to length 14. Tests: hand-written cases, **every** string over `[` `]` up to length 10, 80 random strings of length 11-40. |
| P043 pairs_sum_to_zero | The reference also calls `pairs_sum_to_zero('')` (expects `False`): a correct list solution that does `l.sort()` crashes there and is rejected by the reference (example Submission 1). I include `''` once. "Distinct" = distinct positions, so `[0, 0] -> True`, `[0] -> False`. |
| P064 vowels_count | `''` must give 0 (the textbook solution crashes, the reference expects 0). 'y'/'Y' counts only as the last character. Only letters/digits/`-_'` in test words, no whitespace. |
| P075 is_multiply_prime | Negative numbers, 0 and 1 are tested (`-98 -> False`). Statement says a < 100, but HumanEval's own cases (105, 125, 126, 729, 891, 1001) and a few more are included; only numbers whose prime factors are all <= 97 are used above 100, where "exactly three prime factors counted with multiplicity" and the textbook triple loop agree. -60..99 are all tested. |
| P077 iscube | Exact integer arithmetic (binary search oracle). Includes negatives, 0, +/-1, neighbours of cubes, cubes of 12345, 999999, 10**9, `987654321` and `99999999999999999999999999` (the reference times out linear-search submissions on both). Float-cube-root submissions pass as long as they are right on these (all true cubes used have root <= 1e9). |
| P055 fib | `fib(0) == 0`, `fib(1) == 1`; n up to 100 incl. `fib(63)` (exponential recursion times out, as in the reference). A float (Binet) formula is wrong from n = 71 on and is rejected. |
| P095 check_dict_case | Correct semantics (not the buggy textbook loop): False for `{}`; False if any key is not a `str`; otherwise all keys `islower()` or all keys `isupper()`. Keys such as `'5'`, `''` are neither -> False (reference: `{'p':…,'5':…,'a':…}` -> False). Mixed case violations are placed at any position (also 3rd+ key). |
| P125 split_words | Whitespace branch uses `.split()` semantics (runs of spaces collapsed, leading/trailing spaces dropped, reference expects `['Hello', ',Helaabc123lo?', 'rld', '!']` for a double space). Comma branch tested only with strings without empty fields (so `split(',')` and `replace(',',' ').split()` agree; the reference accepts the former). Count branch: lower-case letters with odd alphabet index (b, d, f, …, z); ASCII-only test text, no tabs/newlines. |
| P111 histogram | Single-letter tokens separated by single spaces, plus `''` -> `{}`. Dict compared irrespective of order. |
| P160 do_algebra | Oracle is `eval` of the built expression (Python precedence, `**` right-associative, `//` floors). Operands are small non-negative ints, no division by zero, no `**` towers that explode. Includes `2**3**2`, `8//3*2`, `['**','*','+'],[2,3,4,5] -> 37`. |
| P035 max_element | Non-empty int lists (incl. all-negative lists and ascending sorted lists of 33-45 elements, which time out the "call the recursion twice" solution exactly like in the reference), lengths up to 100. |
| P107 even_odd_palindrome | n in 1..1000 (stated range); palindromes counted by the value's parity, result must be a tuple `(even, odd)`. |

Other tasks (no deviation seen): P015 (n = 0…200, `' '.join`), P019 (valid number words only, duplicates kept, `''` -> `''`,
single spaces), P028 (list of strings incl. `[]`, empty strings, unicode; `List` must be imported by the submission itself),
P053 (ints, negative and huge), P121 (non-empty int lists with negative numbers; odd = `x % 2 == 1`, "even positions" = index 0, 2, …),
P131 (positive ints up to 1e18; all-even digits -> 0).

## Things deliberately not tested (outside what the statements allow)

Empty lists for `max_element`/`median`/`solution`, non-letter tokens in `histogram`/`sort_numbers`, `n < 0` for `fib`,
`string_sequence`, `a >= 100` with a prime factor > 97, operand 0 after `//`, tabs/newlines in `split_words`, non-ASCII letters.

## Own validation

* `tests/run_examples.py`: the 60 graded example submissions -> 60/60 identical verdicts.
* `tests/sanity.py`: ~125 hand-written submissions (several correct variants per task — loops, recursion, memoisation, stack,
  regex-free, statistics.median, manual precedence parser for P160, ... — and many typical wrong ones) plus robustness cases
  (infinite loop at import, `sys.exit`, `os._exit`, `input()`, memory bomb, swallowed timeout, deep recursion, sleep,
  missing/non-callable function, lying `__eq__`, NaN, noise on stdout). All behave as intended.
