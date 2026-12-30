# DECISIONS

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`; it never raises (any internal error -> "FAIL").

## How a submission is checked (all tasks)

* The grader generates a fixed, deterministic list of inputs per task (hand-picked edge cases, the examples of the
  statement, plus seeded random ones; 64-130 calls per task) and computes the expected outputs with its own
  trusted implementations written from the problem statement. The sample solution was only used as a cross-check
  (it passes everything), it is not the oracle.
* The submission is written to a temp dir and run in a fresh `sys.executable -c <harness>` subprocess
  (empty cwd, stdin = /dev/null, stdout/stderr discarded, own process group, `RLIMIT_AS` = 6 GiB,
  BLAS threads = 1). The child only receives the *inputs*; it returns a type-tagged encoding of every result and the
  parent does all comparisons.
* The module is executed as `solution` (so `if __name__ == "__main__":` blocks do not run), stdout/stderr output of
  the submission is ignored (printing is fine).
  Stray exceptions raised by module-level code *after* the target function was defined are tolerated (the function
  is what is graded); an exception before the `def` simply means the function is missing -> FAIL.
* Every call gets a deep copy of the arguments (a submission that mutates its input does not affect later calls).
* FAIL if: syntax/compile error, target function missing/not callable, any call raises, a call takes > 4 s
  (SIGALRM, `BaseException`-derived so `except Exception` cannot swallow it), module-level code runs > 5 s,
  the total call time exceeds 14 s, the child is killed by the hard 22 s parent timeout (whole process group),
  crashes (`os._exit`, memory blow-up...), or any result is wrong. A normal verification takes ~0.05 s - 2 s; the worst
  case (infinite loop) ~5 s.
* Output comparison is **type strict** wherever the statement fixes the type: `list` != `tuple`, `bool` != `int`,
  `int` != `str`; ints must be `int` (numpy scalars are converted to Python scalars, numpy arrays are rejected).
  Floats are compared with `abs(e-g) <= max(1e-9, 1e-9*|e|)`, `nan`/`inf` never match; a float task accepts an
  `int` result when numerically equal (P045, P021).
* No prelude is injected: a submission that uses `List` without importing it crashes -> FAIL, as it would anywhere.

## Per task

| Task | Valid inputs used | Expected / comparison | Notes |
|---|---|---|---|
| P001 `separate_paren_groups` | strings made of balanced, top-level-separate groups with arbitrary spaces (also none between groups: `"()()"`, leading/trailing blanks, depth up to 40) | list of `str`, groups without spaces, in order | empty / blank string not used (statement says "multiple groups") |
| P003 `below_zero` | lists of ints, incl. `[]`, balance exactly 0, negative only at the last op, 2000-long lists | exact `bool` (`True`/`False`, `1`/`0` rejected) | `[]` -> `False` |
| P021 `rescale_to_unit` | lists of >= 2 ints/floats with `min < max` (negatives, large ranges, 2 elements) | list of numbers, same length, float tolerance 1e-9 | all-equal lists are **not** tested: the statement does not define them (sample solution returns zeros) |
| P044 `change_base` | `x` >= 1 (up to 1e12), base 2..9 | exact `str` | `x = 0` **not tested** (`'0'` vs `''` both defensible); negative x / base outside 2..9 not tested |
| P045 `triangle_area` | positive ints and floats | `a*h/2`, tolerance 1e-9, int or float result accepted | `a*h//2` is rejected (7.5 vs 7) |
| P049 `modp` | `n >= 0` (up to 1e6), `p >= 2` (up to 2^61-1) | `pow(2, n, p)`, exact `int` | `p = 1` not tested; n <= 1e6 so both naive loops and `2**n % p` are fast enough |
| P051 `remove_vowels` | strings with ASCII letters, digits, punctuation, spaces, `\n`, `\t` | exact `str` with `aeiouAEIOU` removed (y is a consonant) | newlines/whitespace must be preserved; no non-ASCII text |
| P068 `pluck` | lists of non-negative ints incl. `[]` (statement example 3 allows it), all-odd, ties, zeros, a 10000-long list | exact `list` `[value, index]` (tuple rejected) or `[]` | smallest even value, smallest index among ties; 0 counts as even |
| P079 `decimal_to_binary` | ints >= 0 (incl. 0 -> `"db0db"`, up to 2^62) | exact `str` `"db" + bin + "db"` | negatives not tested |
| P087 `get_row` | ragged nested int lists (empty rows, empty list), int x | exact `list` of `tuple`s `(row, col)`, rows ascending, columns descending | list-of-lists output rejected (statement says tuples) |
| P091 `is_bored` | text built from words with `.`, `?`, `!` delimiters (also `..`, `?!`, one or more spaces after a delimiter, no final delimiter, `""`) | exact `int`: number of sentences whose first word is exactly `I` (case sensitive; `It`, `Is`, `II`, `Iam`, `i` do not count) | **not tested** (ambiguous): a sentence consisting of just `I`, `I'm`/`I,`, text glued to the previous delimiter (`?I am`), blanks at the very start of the text |
| P097 `multiply` | ints, any size; negative numbers only if their unit digit is 0 or 5 (e.g. -15 as in the statement) | exact `int` product of unit digits | for e.g. -19 the "unit digit" is 9 by `abs()` but 1 by Python's `% 10`; the statement does not say, so both readings pass (the sample solution uses 9, the widely copied one uses 1) |
| P108 `count_nums` | ints (neg., 0, up to 1e12), `[]` | exact `int`; digit sum of the *signed* number: first digit negative for negatives; `0` has sum 0 -> not counted | `-11` -> 0, `-123` -> 4 |
| P117 `select_words` | strings of ASCII letters and spaces (also repeated / leading / trailing spaces, `""`), `n >= 1` | exact `list` of words in order, a consonant = a letter not in `aeiou`, case-insensitive (`y` is a consonant) | `n = 0` not tested ("natural number") |
| P122 `add_elements` | non-empty int lists, `1 <= k <= len`; values: 0..99, >= 100, -9..-1, <= -100 | exact `int`: sum of elements of `arr[:k]` with at most two digits | **negative two-digit numbers (-10..-99) never generated**: "two digits" vs `len(str(x)) <= 2` (which excludes them) disagree among common solutions and the statement does not say |
| P129 `minPath` | permutation grids N x N (N = 2..8), k >= 1 (k <= 16 for 2x2, <= 11 for 3x3, <= 10 for 4x4, <= 7 for 5x5, <= 5 for N >= 6) | exact `list` of ints; expected values computed by an independent DP over the lexicographically smallest path (not by the "1, min-neighbour, 1, ..." shortcut) | k is kept moderate so a correct exhaustive DFS (exponential in k) also passes; shortcut / DP solutions are naturally fine |
| P140 `fix_spaces` | strings of letters, digits, `_`, `-` and spaces (runs of 1, 2, 3, 4+ spaces anywhere: start, middle, end) | exact `str`: runs of 1-2 spaces -> that many `_`, runs of >= 3 -> one `-`; only the space character counts | texts that **end in exactly two spaces** are not tested: the widely copied reference code outputs one `_` there although the statement says `__` |
| P142 `sum_squares` | int lists length 0..40, values to +-1000 | exact `int`; index % 3 == 0 -> x^2, else index % 4 == 0 -> x^3, else x; 0-based; `[]` -> 0 | |
| P148 `bf` | all 64 ordered pairs of valid names + invalid names (`Pluto`, `""`, ...) | exact `tuple` (a plain string `"Venus"` or a list is rejected) of planets strictly between the two, in order of distance from the Sun, `()` if a name is invalid or the two planets are equal/adjacent | the statement example `("Venus")` is read as the 1-tuple `("Venus",)` (the statement says "a tuple"); names are case-sensitive as written, lower-case names are not tested |
| P150 `x_or_y` | `n >= 1` (prime squares such as 9409, primes up to 999983, 1 -> y), x/y ints or strings | returns `x` iff n is prime, else `y` (identity/equality, type strict) | `n <= 0` not tested (naive `range(2, n)` solutions answer differently); n <= 1e6 so an O(n) loop is accepted |

## Other judgement calls

* Efficiency: limits are generous (4 s per call, 14 s total) and sized so that the obvious naive algorithm of each task
  passes (O(n^2) prefix sums on 2000 elements, O(n) primality up to 1e6, `range(n)` loop for `2^n mod p` with n = 1e6,
  exhaustive search for P129 within the sizes above). Only clearly wrong complexity (e.g. exponential on 10000 elements) fails.
* Printing, extra helper functions, imports, type hints and `__main__` blocks are all fine.
* Self tests live in `selftest/` (`selftest.py`: ~125 correct and deliberately wrong/pathological programs,
  `canonical_variants.py`: well-known textbook variants, `run_reference.py DIR`: runs a directory of `<task>.py`).
