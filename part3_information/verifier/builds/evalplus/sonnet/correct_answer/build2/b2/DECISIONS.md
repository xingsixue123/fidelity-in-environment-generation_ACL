# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"` and is self-contained (no data files).

## Mechanics (all tasks)
* The submission never runs in the grader process. One subprocess (`sys.executable`, new session, empty cwd,
  stdin/stdout/stderr = /dev/null, `RLIMIT_AS` 4 GiB, CPU/file-size limits, BLAS threads = 1) exec()s the code as a module
  named `solution` (so `if __name__ == "__main__"` blocks do **not** run), calls the target function once per test
  input (fresh argument objects) and writes only the *outputs* to a result file (type-tagged JSON, no pickle).
* Expected values are computed in the grader process by independent oracles written from the statements; the
  subprocess never sees them. Comparison is **strict** (`int` != `float` != `bool`, `list` != `tuple`) except where
  noted (P047). numpy scalars/arrays returned by a submission are converted with `.tolist()`; subclasses of
  `str/list/dict` are accepted as their base type.
* Time limit 15 s wall clock for the *whole* run (typical correct solutions need < 1 s; the slowest cases are
  naive-recursive `fib` up to n=30 ≈ 1.4 s and O(n²) `pairs_sum_to_zero` on 1200–1500 elements ≈ 1–3 s).
  Timeout, crash at import, missing function, exception on any input, `sys.exit`, wrong value/type => FAIL.
* Recursion limit is raised to 10000 in the subprocess so plain recursive solutions (e.g. recursive `concatenate`,
  `solution`, `string_sequence`) are not penalised for list/n sizes up to a few thousand. Inputs are kept below that.
* `typing` names (`List`, `Dict`, ...) are pre-injected into the module namespace, so a submission that copies the
  signature `List[str]` but forgets `from typing import List` is not failed for that alone.
* Inputs never include things the statements leave undefined (see per task); each oracle was cross-checked
  (P160 against Python `eval`, P077 against exact integer search, P132 against the classic greedy-matching solution).

## Per task
* **P015** `string_sequence`: n = 0..40, 50, 99–101, 500, 1000, 2000, some random ≤ 3000. Negative n not tested. Exact string.
* **P019** `sort_numbers`: single-space separated number words incl. `''` (zero numerals -> `''`), duplicates, all ten,
  reversed, random up to 300 words. Multiple/leading/trailing spaces not tested. Exact string.
* **P028** `concatenate`: `[]`, lists with empty strings, unicode, whitespace, long strings, lists up to 400 items.
* **P035** `max_element`: non-empty lists of ints (negatives, duplicates, big ints, up to 5000 items) and of floats; never
  mixed int/float lists. Return type must equal the element type.
* **P043** `pairs_sum_to_zero`: "two distinct elements" = two different *positions* (so `[0, 0]` -> True, `[0]` -> False,
  `[3, 3]`/`[2, 2, -4]` -> False); `[]` -> False. Must return a real `bool`. Lists up to 1500 elements.
* **P047** `median`: true median (odd length: middle element; even length: mean of the two middle values).
  **The docstring example `median([-10, 4, 6, 1000, 10, 20]) -> 15.0` is wrong** (sorted: -10, 4, 6, 10, 20, 1000 -> (6+10)/2 = 8.0);
  the grader follows the mathematical definition (and the reference solution), not that example. Numeric comparison is
  lenient on int vs float (3 == 3.0; relative tolerance 1e-9 for even length); non-numeric / bool / nan results fail.
  Non-empty lists only.
* **P053** `add`: ints incl. negatives and very large ints; result must be an `int` (float result fails).
* **P055** `fib`: n = 0..30 (`fib(0)=0`, `fib(1)=fib(2)=1`). Max n is 30 so that the textbook exponential recursion is still
  accepted (it is correct, just slow); result must be `int`.
* **P064** `vowels_count`: a/e/i/o/u in either case, plus `y`/`Y` only as the last character; `''` -> 0. Letters only
  (no punctuation/digits in inputs).
* **P075** `is_multiply_prime`: all a = 1..99 (statement: a < 100; 0 and negatives not tested). True iff a has exactly three
  prime factors counted with multiplicity (8 = 2·2·2, 12, 18, 27 ... are True, as in the classic solution); must return `bool`.
* **P077** `iscube`: negatives and 0 included; cubes and cube±1/±2 up to |a| ~ 10^15, random large ints, all of -300..300.
  Catches `int(a ** (1/3))` truncation (64), complex results for negatives, `is_integer` float tricks, small-range searches.
* **P095** `check_dict_case`: False for `{}`, False if any key is not a `str`, else True iff all keys are lower-case or all
  upper-case (`str.islower/isupper` semantics). Checks **all** keys (the classic reference code only looks at the first two
  keys; the statement says "all keys", so `{"a":1,"b":2,"C":3}` -> False). Keys without any cased character (`"1"`, `""`)
  are never used because the statement does not define them. Values are irrelevant. Must return `bool`.
* **P107** `even_odd_palindrome`: every n = 1..1000 (the stated range); result must be a `tuple` `(even_count, odd_count)` of ints.
* **P111** `histogram`: single-space separated lower-case letters, `''` -> `{}`; all letters with the maximal count (ties
  all returned); dict equality (order irrelevant), counts must be `int`.
* **P116** `sort_array`: only **non-negative** integers (incl. 0, duplicates, empty list, values up to 1e9, up to 2000 items); order
  = (number of 1 bits, value). **All three docstring examples contradict the prose rule** (e.g. `[1,5,2,3,4]` has popcounts 1,2,1,2,1,
  so the rule gives `[1,2,4,3,5]`, not `[1,2,3,4,5]`; `[1,0,2,3,4]` -> `[0,1,2,4,3]`) and the example with negatives is outside the
  stated domain; the grader follows the prose rule (same as the reference solution) and never tests negative numbers.
  Result must be a `list`.
* **P121** `solution`: sum of odd values at 0-based even indices (`[5,8,7,1]` -> 12); non-empty lists of ints incl. negatives
  (Python parity: -3 is odd), up to 5000 items. Must return `int`.
* **P125** `split_words`: if a space is present -> `txt.split()` (so commas inside words are kept); elif a comma -> split on `,`;
  else count of ASCII lower-case letters with odd alphabet index (b, d, f, ...). Inputs contain no leading/trailing/
  repeated separators, no tabs/newlines and no non-ASCII (the statement does not define those). `''` -> 0. Words
  -> `list` of `str`, count -> `int`.
* **P131** `digits`: n = 1..2000, plus many larger ints up to 1e15 (all-even-digit numbers -> 0, zeros inside numbers ignored,
  e.g. 105 -> 5). Must return `int`.
* **P132** `is_nested`: statement says "valid **subsequence** of brackets where at least one bracket is nested", i.e. the
  string must contain `[[]]` as a (not necessarily contiguous) subsequence; equivalently the classic greedy-matching solution.
  Tested on **every** bracket string of length <= 8 plus random strings up to 30 chars, plus a few ~100-char strings
  (`'[][][]'`, `'[][]]'`, `'[[][]'` -> True; `'[][]'`, `']['`, `'[[[['` -> False). Must return `bool`.
  NOTE: the supplied reference `P132.py` only looks at contiguous balanced substrings and so returns False for `'[][][]'`,
  `'[][]]'`, `'[[][]'` ...; the grader therefore returns FAIL for that reference (it differs from the statement on roughly
  30 % of all bracket strings up to length 12). All other 19 reference solutions PASS.
* **P160** `do_algebra`: ~190 expressions (hand-picked + random, 1–7 operators, operands 0..40, small exponents) evaluated with
  real Python precedence/associativity (`**` right-associative and tightest, then `*` `//` left to right, then `+` `-`).
  Zero divisors and astronomically large powers are never generated. Must return `int`. Left-to-right evaluators,
  left-associative `**`, true division, etc. fail.

## Self-test
`test_grader.py` (run `python3 test_grader.py [TASK...]`, `V=1` for verbose) contains about 190 correct and wrong submissions
(including hangs, memory bombs, `sys.exit`, import-time `input()`, wrong types ...); all behave as expected.
