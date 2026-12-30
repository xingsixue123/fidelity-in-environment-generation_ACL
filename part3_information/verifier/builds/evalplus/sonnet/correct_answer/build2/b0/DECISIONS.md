# DECISIONS — hidden grader for tasks P001 … P150

Deliverable: `verifier.py` (`verify(task_id, code) -> "PASS" | "FAIL"`). No data files are needed.
Extras (not needed at grading time): `selftest/run_selftest.py` (correct + deliberately wrong programs per task,
plus hostile/noisy programs), `selftest/check_cases.py` (validity checks of the generated inputs).

## How grading works (all tasks)

* Each task has an in-file oracle (a plain implementation of the statement) and a deterministic input generator
  (hand-written edge cases + seeded random cases, about 100–220 cases per task). Expected values are computed by the
  oracle, never taken from the submission or from the examples alone.
* The submission is run in a **separate `python -I` subprocess** (own process group/session, stdin/stdout/stderr
  → /dev/null, cwd = empty temp dir, RLIMIT_AS 4 GiB, RLIMIT_CPU, RLIMIT_FSIZE, wall-clock timeout 12 s for the
  whole run, then the process group is SIGKILLed). All cases of a task are run in one child process; results come
  back through a JSON file with type tags (no pickle), and are compared in the parent.
* The submission's source is `exec`-ed with `__name__ = "submitted_solution"`, so `if __name__ == "__main__":`
  blocks (doctests, demo code, `input()` loops) are not run. Printing is harmless (output is discarded).
  Each call gets a deep copy of the arguments, so a function that mutates its input does not disturb later cases.
* Leniency about the *form* of the submission: a UTF-8 BOM is ignored; if the text does not compile but contains
  Markdown code fences, the fenced blocks are used; an exception/`sys.exit` raised at module level *after* the
  function was defined does not by itself fail the submission (the function is still tested).
  Syntax errors, a missing/non-callable function, an exception inside the function on any case, a hang
  (> 12 s total), memory blow-up or a hard crash → FAIL.
* Comparison is strict about structure: `bool`/`int`/`str`/`list`/`tuple`/`None` types must match what the
  statement says (a list is not a tuple, `1` is not `True`, an `int` is not accepted where a `str` is expected).
  Floats (P021, P045) are compared with abs/rel tolerance 1e-9 and may be returned as `int` or `float`.
  numpy scalars returned inside results are converted to Python scalars; numpy arrays are not accepted as lists.
* Time: the statements give no input-size bounds, so inputs are kept small enough that straightforward O(n)/O(n²)
  or even exhaustive solutions pass in well under a second; only clearly non-terminating/very slow code fails.
* `verify` catches everything (`BaseException`) and returns "FAIL"; unknown task ids / non-string code → "FAIL".

General policy for ambiguous statements: where the statement (or its examples) really leaves the behaviour open and
common implementations disagree, **that input is not tested** (both readings pass). Where the statement is clear
but a well-known "canonical" implementation deviates from it, the **statement wins** (these are listed below as
"strict"). Every reference solution provided (`ref_A`) passes the grader.

## Per-task decisions

**P001 separate_paren_groups** — valid inputs: concatenations of balanced, non-nested-in-each-other primitive groups,
with arbitrary runs of ASCII spaces anywhere (also leading/trailing, also no spaces at all, also empty/blank string →
`[]`). Output must be a `list` of `str` without spaces, in order. Depth up to 40, up to 200 groups.

**P003 below_zero** — lists of ints (empty list → `False`). "Falls below zero" is strict `< 0` (balance exactly 0 is
not below). Must return a real `bool`. Includes lists of up to 6000 items and values up to 1e12.

**P021 rescale_to_unit** — lists of ≥ 2 floats, **not all equal** (the statement cannot be satisfied when min == max,
so that input is not tested). Result: list of floats equal to `(x-min)/(max-min)` within 1e-9. Inputs are
well-conditioned (no huge offset relative to the range) so any algebraically equivalent formula passes.

**P044 change_base** — `x` ≥ 0 (arbitrary size, up to 2^100), `base` in 2..9. Must return a `str` of digits, most
significant first, no leading zeros. **x = 0 must give `'0'`** (strict: `''` is not a representation of zero).
Negative x / bases outside 2..9 are not tested.

**P045 triangle_area** — positive ints and floats; expected `a*h/2` (so `5,3 → 7.5`; integer division fails).
Tolerance 1e-9, int or float result accepted.

**P049 modp** — n ≥ 0 up to 10^6, p ≥ 1 up to ~1.8e19; expected `pow(2, n, p)`. Both loop-multiplication and `pow`
pass (n is small enough that even `2**n % p` finishes). The degenerate pair (n = 0, p = 1) is not tested (a
loop-based "canonical" gives 1, the mathematical value is 0). Must return an `int`.

**P051 remove_vowels** — vowels are `aeiouAEIOU` only (`y` is kept); everything else (digits, punctuation, spaces,
newlines) is kept unchanged, no stripping. Strings up to 20 000 characters.

**P068 pluck** — arrays of non-negative ints, length 0 … 10 000 (empty array → `[]` although the constraint says ≥ 1,
because Example 3 shows it). Result is a `list` `[value, index]` (tuple is wrong) with the smallest even value and
its **first** index; `0` is even; no even value → `[]`.

**P079 decimal_to_binary** — non-negative ints, including 0 (→ `"db0db"`) and values beyond 64 bits. Negative numbers
are not tested.

**P087 get_row** — nested lists of ints with rows of different (also zero) lengths; also `[]`. Result must be a `list`
of `(row, col)` **tuples**, rows ascending, columns descending within a row (a list of lists is wrong, as the
statement says tuples).

**P091 is_bored** — sentences are delimited by `.`, `?`, `!` (also without a following space, repeated delimiters,
trailing delimiter/spaces). A boredom starts with the *word* `I`: `"I am …"` counts; `"It"`, `"Is"`, `"In"`,
`"India"`, lower-case `"i"` and `"I"` in the middle of a sentence do not. **Not tested (ambiguous):** a sentence that
is just `I` / `I` followed only by whitespace, `I'm`, `I,`, leading whitespace/newlines/tabs before the first `I`,
non-space whitespace after `I`. Every tested case gives the same count under the common "regex split + `[:2]=='I '`"
reading and under the "split on delimiters, strip, startswith `'I '`" reading (checked in `selftest/check_cases.py`).

**P097 multiply** — product of the unit digits of the two integers, where the unit digit of a negative number is the
last digit of its absolute value (`14,-15 → 20`; `-17` has unit digit 7, so `multiply(-17, 27) == 49`).
**Strict:** the common `abs(a % 10) * abs(b % 10)` is wrong for negatives such as −17 (Python gives 3) and fails.
Inputs: ints from −1e8 … 1e8 and some up to 1e18, including 0.

**P108 count_nums** — number of elements whose signed-digit sum is > 0 (for negative n the first digit is negative:
−123 → −1+2+3 = 4 counts; −11 → 0 does not; 0 → 0 does not). Empty list → 0. Must return an `int`.

**P117 select_words** — input only letters and spaces (leading/trailing/multiple spaces allowed, empty string → `[]`);
`y` is a consonant (confirmed by "Mary" in the example), case-insensitive; n ≥ 1 (n = 0 is not tested: "natural
number" is ambiguous and the result would depend on the reading). Result: list of the words in order (duplicates kept).

**P122 add_elements** — sum of the elements among the first k (1 ≤ k ≤ len) that have at most two digits.
**Strict:** the minus sign is not a digit, so −57 and −99 count (|x| < 100), −100 and 100 do not; this follows the
statement and the provided reference, and fails the `len(str(x)) <= 2` reading which drops −10…−99.
Includes 0, ±9/10, ±99/100, ±101 and large values.

**P129 minPath** — N×N grids (N = 2…10) that are genuine permutations of 1..N², k ≥ 1. The minimum path always starts
at 1 and alternates `1, m, 1, m, …` with m the smallest neighbour of 1 (oracle checked against brute force on
300 random small cases). Result: `list` of ints of length k. Because the statement sets no bound on k, sizes are
kept small (k ≤ 12 for N=2, ≤ 10 for N=3, ≤ 8 for N=4, ≤ 3–6 for bigger N) so an exhaustive search over all paths
still passes within the limit; wrong solutions (wrong start, wrong neighbour choice, wrap-around, distinct-cell
paths, …) are caught by these cases.

**P140 fix_spaces** — only the ASCII space character is considered (tabs/newlines are not tested). A run of 1–2
spaces becomes that many `_`; a run of ≥ 3 spaces becomes a single `-`; applies at the start, middle and end of the
string (**strict:** a trailing run of two spaces gives `__`; the well-known canonical code that gives a single `_`
there is wrong and fails). Text may contain `_`, `-`, digits, letters. Empty string → `""`.

**P142 sum_squares** — index 0-based; i % 3 == 0 → square, else i % 4 == 0 → cube, else unchanged; sum returned as
an `int`. Includes negative values, empty list → 0, lists up to 1000 items.

**P148 bf** — all 64 pairs of valid names plus invalid names (`Pluto`, `Sun`, `Moon`, `Ceres`, `""`, `Marss`, …) in
either position; same planet or neighbouring planets → `()`. Result must be a **tuple** in order of distance from the
Sun, in particular a one-element tuple `("Venus",)` for `bf("Earth","Mercury")` (the statement's `("Venus")` is just a
typographic form of a tuple; a bare string is rejected). Lower-case/oddly cased names are not tested (ambiguous).

**P150 x_or_y** — returns `x` iff `n` is prime, else `y` (compared with the same strictness as above; x/y are ints,
strings or lists, never equal to each other). n from 0 up to about 1.0e6 (small primes, Carmichael numbers,
squares of primes, semiprimes, primes near 10^6 so that O(n) trial division still passes). **Strict:** 0 and 1 are not
prime (→ `y`). Negative n is not tested.

## Known limits / things deliberately not covered

* Behaviour on inputs outside the statements (negative bases, k > N² constraints, non-string planet names, …).
* Floating-point differences below 1e-9 are ignored (P021, P045).
* Pure performance: only runs longer than 12 s in total (or > 4 GiB memory) are treated as failures.
