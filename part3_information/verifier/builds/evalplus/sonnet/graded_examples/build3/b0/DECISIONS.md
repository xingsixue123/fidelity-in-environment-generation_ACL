# DECISIONS — hidden grader for P001 … P150

Deliverable: `verifier.py` (self-contained, standard library only; no data files needed) with
`verify(task_id, code) -> "PASS" | "FAIL"` (and a helper `verify_detail` that also returns a message).
Self-tests (not part of the deliverable) are in `selftest/`: `run_examples.py` replays the 60 graded example
submissions (all 60 verdicts reproduced), `run_variants.py` runs ~120 hand-written correct / wrong / hostile programs.

## What the examples told me about the reference grader

* The submission text is executed **as is** as a standalone program: a stray first line `python` gives
  `NameError` ("could not be loaded") -> FAIL; a truncated file is a `SyntaxError` -> FAIL; a missing
  `import re` is only noticed when the function is called -> FAIL. So: no markdown stripping, no injected imports
  (not even `typing`; a program that uses `List` without importing it fails to load).
* Expected values come from a corrected "EvalPlus-style" reference, not from the (buggy) original HumanEval
  solutions: `multiply(-6,-9)` = 54 (true unit digits), `add_elements` uses |x| < 100 (negatives!),
  `x_or_y(-2,0,1)` = 1 (negatives are not prime), `change_base(0,3)` = '0', `modp(0,1)` = 0 / `modp(19,2)` = 0
  (so p = 1, 2 are valid), `count_nums` signed first digit, etc.
* Floats are compared with a small tolerance (rounding to 2 decimals fails, `18.375` vs `18.38`), everything else
  by Python `==` (so a list is not a tuple, `'0'` is not `0`).
* Tests include degenerate inputs (`''`, `[]`, `[[]]`, `0`, equal planets, trailing spaces, ...).

## Global decisions

* **Isolation**: the grader process never runs submitted code. Per call: build cases + expected values in the
  parent (own reference implementations, pickled), start `sys.executable` on a small runner in a fresh temp dir
  (own process group, stdin/stdout/stderr = /dev/null, 4 GiB address-space limit, 64 MiB max file size,
  single-thread BLAS env), exec the submission, call the function on every case, write a JSON verdict file.
  No verdict file (crash, `os._exit`, segfault, memory error, kill) -> FAIL. The whole group is SIGKILLed at the end.
* **Loading**: `exec(compile(code))` in a fresh namespace with `__name__ == "solution"` (so `if __name__ ==
  "__main__":` blocks — doctests, demos, `input()` — do not run). Prints during import/calls are discarded; stdin is empty.
  Any exception / `SystemExit` / timeout while loading -> FAIL. Function missing or not callable -> FAIL.
* **Calls**: positional arguments, a fresh `deepcopy` of the arguments for every call (mutating the input is not
  penalised, as the expected value is computed beforehand).
* **Time limits**: 5 s for loading the program and 5 s per call (SIGALRM), 20 s for the whole run (a program that
  swallows the alarm is killed by the total limit). A correct, reasonably efficient solution needs < 0.2 s in total.
  First failure stops the run.
* **Comparison**: exact `==` (the result must be of the type the statement asks for: list vs tuple, str vs int, list of
  tuples vs list of lists are all distinguished, since `[]!=()` and `[(0,0)]!=[[0,0]]`). `True == 1` is accepted
  (the grader does not insist on `bool` for P003/P150-style results). Floats (P021 list, P045 scalar): accept if
  `|out-exp| <= 1e-6 + 1e-7*|exp|` elementwise (same rule as `numpy.allclose`); P021 must return a `list` of
  the same length. Non-numeric / NaN output -> FAIL.
* **Valid inputs** are chosen from the statement (and the contracts the EvalPlus-style tests imply); I avoided inputs
  where the statement is ambiguous and a sensible implementation could differ from the reference (listed per task).
  Random cases use fixed seeds, so the grader is deterministic. Each task has 85–490 cases: the statement's own
  examples, classical HumanEval base tests, hand-made edge cases, and seeded random inputs.

## Per task

* **P001 separate_paren_groups** — strings over `(`, `)`, ` ` that are balanced (spaces anywhere, also inside groups,
  leading/trailing, groups glued `()()()`), incl. `''` and only spaces -> `[]`; deep nesting (400) and 1000 chars.
  Expected: groups with all spaces removed. No other characters are generated.
* **P003 below_zero** — int lists incl. `[]` (False), prefix sum exactly 0 is not "below", dips only at the very
  end, lists of 5000 elements. Result compared with `==`.
* **P021 rescale_to_unit** — lists of >= 2 floats with max > min (never constant lists; ranges >= 0.01, magnitudes
  <= ~1e5, so numerically different but valid formulas stay within tolerance), negatives, duplicates, 2-element
  lists, 500 element lists. Rounded outputs (to 2/4 decimals) fail.
* **P044 change_base** — x >= 0 (incl. 0 -> `'0'`, big ints up to 1e18), base 2..9 (base 10 and above and
  negative x are outside the statement and not tested). Output must be `str`.
* **P045 triangle_area** — positive ints and floats (incl. 10.5, 3.5 -> 18.375, tiny and large values); float
  tolerance as above. `a*h//2` and rounding fail.
* **P049 modp** — n >= 0, p >= 1 including p = 1 (0), p = 2, p up to 10^18+9; n up to 10^6 (linear loops are fine,
  deep recursion on n is not; `n = 1101` is among the cases). `2**n % p`, `pow`, loops and square-and-multiply all pass.
* **P051 remove_vowels** — ASCII strings with letters, digits, punctuation, spaces and newlines; vowels are
  `aeiouAEIOU` only (`y` is kept); nothing else may be removed or stripped; a 20 000-char string.
* **P068 pluck** — non-negative ints, lists of length 0 (-> `[]`) up to 10 000, values up to 10^9 (no sentinel
  such as 1001 may be assumed); ties -> first index; result is a `list` `[value, index]`, `[]` otherwise.
* **P079 decimal_to_binary** — ints >= 0 (0 -> `'db0db'`, powers of two, up to ~10^18); no padding, no `0b`.
* **P087 get_row** — nested lists of ints with ragged/empty rows (`[]`, `[[]]`), x present/absent/negative,
  a 100-row ragged matrix; result a `list` of `tuple`s (row asc, column desc).
* **P091 is_bored** — follows the reference's reading: a sentence (split at `.`, `?`, `!`; whitespace after the
  delimiter is skipped) counts iff it starts with `"I "` (capital I followed by a space). Therefore `'I'` (alone),
  `'Hi. I'`, `'I.'`, `"I'm ..."`, `"I, ..."`, `'i am'`, `'In ...'`, `'II am'` count 0 (a word-based "first word == I"
  solution fails on `'I'`, as in the graded example). Deliberately NOT generated (ambiguous, solutions may differ):
  leading whitespace in the first sentence, an `I` followed by trailing whitespace/tab/newline, text with
  `\t`, `\r`.
* **P097 multiply** — any ints incl. negatives and 0, up to 10^15; unit digits are taken of the absolute value
  (`multiply(-6,-9) == 54`, `multiply(14,-15) == 20`), so Python's `a % 10` on negatives fails.
* **P108 count_nums** — int lists incl. `[]`, 0, negatives (`-1 -> -1`, `-11 -> 0`, `-123 -> 4`), up to 10^9 and
  lists of 5000. A negative number's first digit is negative, the others positive.
* **P117 select_words** — strings of ASCII letters and spaces only (leading/trailing/multiple spaces, all-space and
  empty strings), n = 0..8 (0 is used: `'a'` has 0 consonants); `y` is a consonant, case-insensitive vowels,
  words returned in order with original case. Splitting on single spaces (empty words) fails.
* **P122 add_elements** — int lists (len 1..100, negative values, boundaries 99/100/-99/-100/0), 1 <= k <= len;
  elements with at most two digits means -99..99. Digit-count-by-`len(str(x))` fails.
* **P129 minPath** — N x N permutations of 1..N^2, N = 2..10, k = 1..25 for N <= 6 (so k > N^2 occurs), k up to 60,
  and k = 100/150/200 for single grids; the answer is `[1, m, 1, m, ...]` with m the smallest neighbour of 1.
  Exponential searches (or recursion deeper than ~200) are not accepted. No k beyond 200 is used so
  that memoised recursive solutions are not rejected for hitting the interpreter's recursion limit.
* **P140 fix_spaces** — runs of 1 or 2 spaces become that many `_`, runs of >= 3 become one `-` (leading, middle,
  trailing, all-space strings, `''`). Only the space character is special (tabs/newlines are not generated).
  Deliberately NOT generated: a text that *ends* in exactly two spaces (the original HumanEval reference
  produces a single `_` there, a quirk I am not sure the reference grader fixed; a correct solution would give `__`).
* **P142 sum_squares** — int lists (incl. `[]`, negative, big values, up to 1000 elements); index % 3 == 0 -> square,
  else index % 4 == 0 -> cube, else unchanged. Non-list inputs are not tested.
* **P148 bf** — all 64 ordered pairs of the eight planets (equal or adjacent planets -> `()`), plus invalid names
  (`Pluto`, `Makemake`, `''`, `Sun`, `Jupiterd`, ...) in either position -> `()`. Result must be a `tuple`
  (the `("Venus")` in the docstring is a typo for a one-element tuple). Lower-case/mis-capitalised names are not
  generated (ambiguous whether they count as "correct names").
* **P150 x_or_y** — n from -5 upward incl. 0, 1, 2, negatives, primes, prime squares, semiprimes, primes up to
  ~10^7 (an O(n) trial division over a prime near 10^7 still finishes in about a second; O(n) at ~10^9 would not be accepted);
  x, y are ints (also negative / equal); result is x for primes, y otherwise.

## Known residual risks

* Inputs beyond what I generated that the reference grader may include (very large n for P049/P150, larger k for P129).
* Behaviour on the ambiguous P091 / P140 / P148 inputs listed above is intentionally left untested.
* The `__name__` of the loaded program is not `"__main__"`; a program whose function is only defined under
  `if __name__ == "__main__":` fails.
