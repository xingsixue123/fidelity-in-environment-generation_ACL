# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. It never raises (any internal error → `"FAIL"`).

## How it works

* For each task there is an **oracle** (a small, independent reference implementation written in `verifier.py`) and a
  **deterministic case generator** (hand-picked edge cases first, then seeded random cases; seed = task id, so a
  verdict never depends on luck). Expected values are computed in the grader process, never by the submission.
* The submission is run in a **separate process** (`sys.executable`, own session/process group, cwd = fresh temp dir,
  stdin/stdout/stderr = /dev/null, env without `PYTHON*`, `PYTHONHASHSEED=0`, BLAS threads = 1). The child
  `exec`s the code with `__name__ == "solution"` (so `if __name__ == "__main__":` blocks do not run), looks up the
  required function, calls it on deep copies of the inputs and compares. The verdict is written to a result file; the
  parent only trusts that file (printing "PASS", `sys.exit`, `os._exit`, crashes → no valid verdict → FAIL).
* Limits: 6 s for executing the module body, 4 s per call (SIGALRM), 20 s wall clock for the whole child (then the
  process group is killed), RLIMIT_AS 6 GB, RLIMIT_CPU 60 s, RLIMIT_FSIZE 64 MB. Typical correct submission: 0.05–0.4 s.
* The code is executed **exactly as submitted**: no markdown-fence stripping, no injected imports. A stray first line
  such as `python` (NameError), a ```` ``` ```` fence, a truncated file (SyntaxError), a missing `from typing import
  List`, or a missing function → FAIL. (The reference grader reports such submissions as "could not be loaded".)
* First failing case → FAIL immediately. Any exception, wrong value, wrong container type or timeout → FAIL.
* Comparison (modelled on the reference behaviour seen in the examples = EvalPlus/HumanEval+ style):
  `out == expected` (so `1 == True`, `7.0 == 7` are accepted, but `0` is not `'0'`, a list is not a tuple, a list of
  lists is not a list of tuples); container/str results must have exactly the expected type. Float results
  (P021, P045): `|out-exp| <= 1e-6 + 1e-7*|exp|`, so rounding to 2/3 decimals fails but 1-ulp differences pass.
* Inputs are deep-copied per call, so in-place mutation of the argument by the submission is harmless.

## Reference-grader facts taken from the examples (and what they imply)

* The expected values are those of HumanEval+ *corrected* ground truths, not of the original HumanEval solutions:
  `modp(0, 1) == 0`, `change_base(0, b) == '0'`, `multiply(-6, -9) == 54` (unit digits of the absolute values),
  `add_elements` counts negative numbers with `abs(x) < 100` (`-100 < x < 100`), `is_bored('I') == 0`.
* `select_words` is tested with repeated spaces and n = 0 (words made only of vowels count) → `s.split()` semantics.
* `pluck` is tested with values > 1000 (e.g. 10000); `x_or_y` with negative n; `rescale_to_unit` with exact
  (non-rounded) results.

## Per-task decisions

(All "valid input" statements follow the docstring; I did not test anything the statement leaves open.)

| Task | Valid inputs tested | Expected result / notes |
|---|---|---|
| **P001** `separate_paren_groups` | strings of `(`, `)`, ` ` forming balanced top-level groups (spaces anywhere, leading/trailing, runs of spaces, no spaces between groups, `""`, only spaces, nesting depth up to 150, 6000-char strings) | list of groups with spaces removed; `[]` for empty. Only spaces are used as "ignorable" characters. |
| **P003** `below_zero` | int lists incl. `[]`, balance touching exactly 0, going negative only at the last op, lists of 60 000 ops | `True` iff some prefix sum < 0. Result may be `bool`/int-like (`==`), `None` or strings fail. |
| **P021** `rescale_to_unit` | ≥ 2 numbers (floats, a few ints), not all equal (all-equal is undefined → never tested), offsets, tiny/huge scales, 2000 elements | `(x-min)/(max-min)`, tolerance 1e-6 (+1e-7 rel); must be a `list`. |
| **P044** `change_base` | x ≥ 0 (0, 1, up to 10^30), base 2..9 (statement: base < 10; negative x and base ≥ 10 never tested) | digit string; `x == 0 → '0'`. Must be `str`. |
| **P045** `triangle_area` | positive ints/floats, a few zeros, one 10^20 | `a*h/2`, float tolerance (so `round(...,2)` fails, `10.5, 3.5 → 18.375`). |
| **P049** `modp` | n ≥ 0 (up to 10^6), p ≥ 1 (incl. p = 1, 2, powers of two, p up to 2^70) | `pow(2, n, p)`; `modp(0,1) == 0`, `modp(19,2) == 0`. O(n) loops (n ≤ 10^6) are fast enough; naive recursion on n fails (recursion limit), as it should. |
| **P051** `remove_vowels` | printable ASCII + `\n`, `\t`, empty, vowel-only, y/Y strings, 900-char strings | remove `aeiouAEIOU` only (y is **not** a vowel). Non-ASCII never tested. |
| **P068** `pluck` | non-negative int lists, `[]` (explicit in the statement), all-odd, ties, zeros, values up to 10^6, length-10000 lists | `[min even value, first index]` as a **list**, `[]` otherwise. |
| **P079** `decimal_to_binary` | non-negative ints (0, powers of 2, up to 10^30) | `"db" + bin(n)[2:] + "db"`; `0 → "db0db"`; no zero padding. Negative numbers/floats never tested. |
| **P087** `get_row` | ragged nested int lists, empty list, empty rows, x absent, 150×≤60 table | list of `(row, col)` **tuples**, rows ascending, columns descending inside a row. |
| **P091** `is_bored` | sentences built from words, delimiters `. ? !` (also doubled, `...`, with 0–3 spaces after them, none after the last), `""`, only delimiters | oracle = HumanEval+ semantics: `re.split(r'[.?!]\s*', S)` and count pieces starting with `"I "`. Therefore a sentence that is just `"I"` (`'I'`, `"Hello. I"`) counts **0** (confirmed by the reference example), `I'm`, `It`, `Is`, `i am` count 0. I deliberately avoid inputs on which natural implementations legitimately disagree with the oracle (leading whitespace at the very start of S, whitespace other than the space character, `"I"` followed only by trailing blanks). |
| **P097** `multiply` | any ints incl. negatives, 0 and huge values | `(abs(a) % 10) * (abs(b) % 10)` (e.g. `-6,-9 → 54`, `14,-15 → 20`). |
| **P108** `count_nums` | int lists incl. `[]`, 0, negatives (first digit negative), up to 10^12, 5000 elements | number of elements whose signed digit sum is > 0 (0 → not counted). |
| **P117** `select_words` | only letters and spaces (statement), runs of spaces, leading/trailing spaces, all-space and empty strings, n = 0..6 | words in order with exactly n consonants (`y` is a consonant, case-insensitive vowels `aeiou`); empty words are never produced (`split()` semantics). |
| **P122** `add_elements` | 1 ≤ k ≤ len(arr) ≤ 100, ints incl. negatives and ±99/±100/±101 boundaries | sum of the first k elements with `-100 < x < 100` (negative numbers count by `abs`). |
| **P129** `minPath` | N×N random permutations of 1..N² (N = 2..10), k from 1 up to 1001 (k > N² is allowed: cells may repeat) | oracle: `[1, m, 1, m, ...]` (m = smallest neighbour of the cell holding 1), cross-checked against a DP. Exhaustive-search solutions are too slow for the larger k and fail (4 s per call). |
| **P140** `fix_spaces` | strings with runs of spaces of length 0–6 and 1000, leading/trailing runs (incl. trailing run of exactly 2), other chars `_ - . , !`, tabs/newlines (not spaces) | each run of ≥ 3 spaces → one `-`, run of 1–2 → that many `_`. |
| **P142** `sum_squares` | int lists up to 5000 long incl. `[]` and negatives | index % 3 == 0 → square (this includes index 0 and 12); else index % 4 == 0 → cube; else unchanged; sum. |
| **P148** `bf` | all 64 ordered pairs of the 8 planets, plus invalid names (Pluto, Makemake, "", misspellings, both invalid, one invalid) | **tuple** of planets strictly between, sorted by distance from the Sun; `()` for equal planets or any invalid name. Case-/whitespace-variants of valid names are not tested (ambiguous). |
| **P150** `x_or_y` | n in −10^6 … 10^6+3 (negatives, 0, 1, 2, primes, prime squares, Carmichael numbers, 999983, 1000003), integer x, y | `x` if n is prime else `y`. Trial division up to n/2 for n ≈ 10^6 is still fast enough. |

## Self-tests (in `selftest/`, not needed at grading time)

* `run_examples.py`: the 60 graded example submissions → all 60 verdicts reproduced (and for the intended reasons:
  e.g. `python` line → load error, `modp(0,1)`, `change_base(0,3)`, `is_bored('I')`, `-6*-9` …).
* `variants.py`/`run_variants.py`: about 45 alternative *correct* implementations and about 90 subtly wrong ones written by me
  (off-by-one, wrong container type, missing edge case, rounding, …) → all classified as intended.
* `run_robust.py`: infinite loops (at import and at call, also with `except BaseException`), `sys.exit`, `os._exit`,
  memory bomb, print spam, `input()`, markdown fence, SyntaxError, missing function, wrong id/None/bytes code.
