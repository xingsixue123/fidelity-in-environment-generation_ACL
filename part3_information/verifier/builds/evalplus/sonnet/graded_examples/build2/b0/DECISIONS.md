# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"` (and `run_detail(task_id, code) -> (verdict, reason)`
for debugging). It only uses the standard library and has no data files.

## How a submission is run

* The parent builds a deterministic (seeded) list of `(args, expected)` cases from its own reference implementation
  of the task, pickles it into a fresh temp dir together with the submission text, and starts
  `sys.executable runner.py` in that dir (own session/process group, stdin/stdout/stderr = /dev/null, address space
  limit 3 GiB, killed with `killpg` afterwards). The reference solutions never enter the submission's process
  except as expected values to compare against.
* The submission source is used **verbatim**: `compile` + `exec` in an empty namespace with `__name__ == "submission"`
  (so `if __name__ == "__main__":` blocks do not run). Nothing is pre-imported for the submission, so a missing
  `import re` / `from typing import List` fails exactly like it would in a plain module (the reference grader did the
  same: P051 sample 2 "NameError", P003/P045/P148 samples that start with a stray `python` line are
  "could not be loaded" -> FAIL; truncated code -> SyntaxError -> FAIL). Markdown fences are *not* stripped.
* Each case is called with a `copy.deepcopy` of the arguments. Per call limit 5 s (`SIGALRM`), load limit 5 s, whole
  child limit 20 s, first mismatch/exception/timeout stops the run with FAIL. Output printed by the submission is
  discarded; `input()` hits EOF (-> FAIL); `sys.exit`, `os._exit`, MemoryError, RecursionError (default limit 1000),
  infinite loops, missing function -> FAIL. `verify` never raises (anything unexpected -> "FAIL").
* A typical call takes 0.05-0.3 s; a hanging submission costs about 5 s (at most 20 s if it swallows the alarm).

## How results are compared

Type-aware comparison, close to the `==` of the reference checks but not looser on containers:

* `str`: exact (type `str`).  `list` / `tuple`: exact container type, same length, elementwise comparison
  (so P148 must return a **tuple**, P087 a **list of tuples**, P068 a **list**; a list where a tuple is expected is a FAIL).
* `float` expected (P021, P045): absolute difference <= 1e-6 (+1e-9 relative). Rounding results (e.g. to 2 decimals) FAILs
  (samples: P021 `round(...,2)` and P045 `round(...,2)` are FAIL in the reference).
* `int` expected: equal int (a float with the same value is tolerated, a `bool` is not); `bool` expected (P003): `==` on bool/int.
* Wrong type (e.g. P044 returning the int `0` instead of `'0'`) -> FAIL.

## Per task (valid inputs and the semantics that are enforced)

Evidence column = what the 3 graded examples told me about the reference grader.

| Task | Valid inputs tested | Enforced semantics / notes |
|---|---|---|
| P001 separate_paren_groups | strings of `(`, `)`, spaces whose parentheses are balanced and form top-level groups; includes `''`, spaces only, many spaces anywhere, deep nesting, adjacent groups `()()()`, 400-char inputs | groups returned without spaces, in order. (Sample: spaces after the last group must not produce `''` groups.) |
| P003 below_zero | lists of ints (empty list, zeros, huge values, 20000 long list) | True iff some prefix sum is `< 0` (strictly). |
| P021 rescale_to_unit | >= 2 numbers with `max > min` (all-equal lists excluded: division by zero is undefined), ints/floats, negatives, scales 1e-3..1e6 | `(x-min)/(max-min)`, tolerance 1e-6. Sample: a submission using `2/(max-min)` FAIL, rounding FAIL. |
| P044 change_base | `x >= 0` (including **0 -> `'0'`**, sample), base in 2..9 (statement: base < 10; base 1 and 10 not tested), x up to 1e18 | string of digits, no padding. |
| P045 triangle_area | positive ints and floats (no zero/negative sides) | `a*h/2`, tolerance 1e-6 (sample: `round(…,2)` is FAIL: 18.375). |
| P049 modp | `n >= 0` up to 5e5, `p >= 1` incl. `p = 1` (-> 0) and `p = 2` (samples: `modp(0,1)==0`, `modp(19,2)==0`), p up to 2^31-1 | `2**n mod p`. Linear loops are fast enough; recursion on `n-1` fails (RecursionError at n=1101, which is the docstring example). |
| P051 remove_vowels | printable ASCII strings, including empty, newlines/tabs, upper/lower case, `y`/`Y` | removes exactly `aeiouAEIOU`; `y` is **not** a vowel (sample). |
| P068 pluck | non-negative int lists, `[]` -> `[]` (even though constraints say length >= 1), duplicates, zeros, no even values, values far above 1000 and up to 1e12 (sample: `[10000,1,1,7,1,1]`), a 10000-element list | `[smallest even value, first index]` as a **list**; `[]` if none. |
| P079 decimal_to_binary | ints >= 0 (0, powers of two, big values to 1e18) | `'db' + bin(n)[2:] + 'db'`; **0 -> `'db0db'`**, no zero padding (both samples). Negative numbers not tested. |
| P087 get_row | ragged lists of small non-negative ints (empty list, empty rows, 100-row case), `x` present or absent, plus negative values | list of `(row, col)` **tuples**; rows ascending, columns descending inside a row. |
| P091 is_bored | strings of words separated by spaces, sentences separated by `.`, `?`, `!` followed by 0-3 spaces; also `''`, only delimiters, `...`, `!!`, trailing delimiter(s) | semantics of the usual reference: split on `[.?!]\s*`, a sentence counts iff it begins with `"I "` (so a lone sentence `"I"` counts **0**: samples `is_bored('I') == 0`; words like `Is`, `IT`, `Iron`, `i` do not count). Deliberately **not** tested because reasonable readings differ: leading whitespace at the start of the input, whitespace between a lone `I` and the delimiter / end of string, tabs/newlines, `I'm` / `I,` tokens. |
| P097 multiply | ints of both signs, 0, up to 1e9 | product of the unit digits of `abs(a)` and `abs(b)`: `multiply(-6,-9) == 54` (sample), `multiply(14,-15) == 20`. Python `%` on negatives (-6 % 10 == 4) is FAIL. |
| P108 count_nums | int lists (empty, 0, negatives, multi-digit up to 1e12) | signed digit sum with only the first digit of a negative number negative; count of sums `> 0` (0 and e.g. -11 -> 0 do not count). Input lists are deep-copied (mutating them is harmless). |
| P117 select_words | strings of letters and spaces: empty, leading/trailing/multiple spaces, mixed case; `n` from 0..8 including **0** (sample: runs of spaces with n=0 must not yield `''` words) | words = whitespace-split tokens; consonants = letters not in `aeiouAEIOU` (`y` is a consonant); order preserved; `''` -> `[]`. |
| P122 add_elements | non-empty int lists up to 100 elements, `1 <= k <= len(arr)`, negatives, +-99/+-100 boundary | "at most two digits" means `abs(v) < 100` (samples: -89, -99 are counted, -100 and 900 are not, -287 / -385 expected). |
| P129 minPath | N x N grids (N = 2..5) that are permutations of 1..N^2, k = 1..12 (including k > N^2, e.g. 2x2 with k=10) | expected path is `[1, m, 1, m, ...]` where `m` is the smallest neighbour of the cell containing 1 (cross-checked against an exhaustive lexicographic DP). Larger k is not tested (exponential-in-k solutions should not be punished). |
| P140 fix_spaces | printable strings with runs of 0-7 spaces (also leading/trailing, only spaces, tabs/newlines) | runs of >= 3 spaces -> one `-`; runs of 1-2 spaces -> that many `_`; trailing single space -> `_` (sample: `'Mudasir Hanif '`). Other characters untouched. |
| P142 sum_squares | int lists (empty, 1000 long, negatives) | index % 3 == 0 -> square; elif index % 4 == 0 -> cube; else unchanged; sum. |
| P148 bf | all 64 pairs of the 8 exact (capitalised) planet names, plus invalid names (`Pluto`, `earth`, `''`, names with spaces, ...) in either position | tuple of planets strictly between the two in orbit order whichever argument is closer; same planet -> `()`; any invalid name -> `()`. Always a tuple (sample: `("Earth","Mercury") -> ("Venus",)`). |
| P150 x_or_y | ints incl. negatives, 0, 1, 2, primes/composites up to 5e6, any int x, y (also x == y) | `x` iff n is prime, else `y`; **n < 2 is not prime** (sample: `x_or_y(-2, 0, 1) == 1`). Primality loops up to `n/2` or `n` for n ~ 1e6 are fast enough; n ~ 1e9 not tested. |

## Validation done

* All 60 graded example submissions (3 per task) were run through the grader: 60/60 verdicts identical to the
  reference grader's (all PASS ones pass, all FAIL ones fail with the same kind of first problem).
* ~60 extra hand-written programs: correct alternative implementations (PASS) and subtly wrong ones (off-by-one,
  wrong rounding, list-vs-tuple, wrong tie-breaking, ...) (FAIL), plus robustness cases (infinite loop, swallowed
  timeout, `sys.exit()`, `os._exit()`, `input()`, memory bomb, infinite recursion, printing megabytes, markdown fences,
  missing function, `__main__` guard) all behaved as intended; no temp dirs are left behind.
