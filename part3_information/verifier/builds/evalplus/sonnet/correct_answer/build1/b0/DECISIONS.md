# Grader decisions

Files: `verifier.py` (the only deliverable besides this note; no data files needed).

## How grading works (all tasks)

* `verify(task_id, code)` never raises. Unknown task id / non-str code / syntax error -> `FAIL`.
* The submission is written to a fresh temp dir and run in a separate process
  (`sys.executable -I verifier.py --worker ...`, stdin = /dev/null, stdout/stderr discarded,
  own process group, 4 GiB address-space limit). Hard wall-clock limit: 16 s for the whole
  test set (correct solutions need well under 1 s; a naive brute-force P129 needs about 5 s).
  Timeout, crash, `sys.exit`, `os._exit`, MemoryError, etc. -> `FAIL` (PASS is only written to the result file by
  the worker after every case has been checked).
* The worker builds all test cases and expected answers *before* it executes the submission.
  The code is exec'd with `__name__ == "solution"` (so `if __name__ == "__main__":` blocks / doctest runners do not
  run), the function is looked up by its exact name, and it is called on a deep copy of the inputs
  for every case. Printing is swallowed. The first wrong answer / exception -> `FAIL`.
* Imports are **not** injected: a submission that uses `List[...]` without `from typing import List` crashes with
  NameError and fails (it is a program that does not run).
* Test cases are deterministic (seeded `random.Random`): hand-written edge cases + doctest/statement examples
  + 40-100 random cases per task. Expected values come from my own reference implementations written from the
  statement (cross-checked against the supplied reference solutions, canonical-style variants, and a brute-force
  P129 search).
* Output comparison is strict about the *kind* of result the statement names: `list` must be a `list`
  (not tuple / ndarray), `tuple` a `tuple`, `str` a `str`, bool a bool (numpy bool accepted), integer results an
  integer (not float, not bool). Float results are compared with a tolerance (see below).
* Where the statement is ambiguous or unspecified, the ambiguous inputs are **not tested** (so either
  reasonable reading passes). Where the statement is clear but a well-known "official" solution would disagree,
  the statement wins. Details per task:

## Per task

| Task | Valid inputs tested | Notes / ambiguous inputs avoided |
|---|---|---|
| P001 separate_paren_groups | strings made of balanced, non-nested-in-each-other groups with arbitrary spaces (0..3 spaces between any chars, leading/trailing spaces), `""` and spaces-only (-> `[]`), up to 150 groups | result must be a list of space-free strings |
| P003 below_zero | int lists incl. `[]` (-> False), exact-zero balance (not below), dip only at first/last element, long lists | balance is checked after every operation |
| P021 rescale_to_unit | >= 2 floats, min != max, negatives, duplicates of min/max, big offsets, 1000 elements | **all-equal lists not tested** (impossible: min->0 and max->1). Float list compared with abs tol 1e-6; must be a list of real numbers |
| P044 change_base | x >= 1 (up to 1e18), 2 <= base <= 9 | **x = 0 and x < 0 not tested** ('' vs '0' ambiguity); base outside 2..9 not tested |
| P045 triangle_area | positive ints/floats (odd products too, so `//2` fails) | zero/negative not tested; compared with rel/abs tol 1e-9 |
| P049 modp | n >= 0 (up to 1e6), p >= 2 (also large / composite / power of two) | **p = 1 not tested**; n = 0 -> 1. n capped at 1e6 so both `pow(2,n,p)` and an O(n) loop pass |
| P051 remove_vowels | arbitrary ASCII text incl. newlines, `''`, upper/lower vowels, 5000-char string | only `aeiouAEIOU` removed, `y` kept; non-ASCII not tested |
| P068 pluck | non-negative int lists, length 0..10000, many duplicates, zeros (0 is even), all-odd, 10000-element arrays | must return a `list` `[value, index]` or `[]` |
| P079 decimal_to_binary | ints >= 0 (up to ~1e18); 0 -> `"db0db"` | negatives not tested |
| P087 get_row | ragged int lists (empty rows, empty list), any int x | must be a list of **tuples** `(row, col)`; columns descending within row |
| P091 is_bored | texts delimited by `.?!` (runs of delimiters, 0..3 spaces after them); sentences starting with `I`, `It`, `Is`, `In`, `Ice`, `i`, `IT`... | **ambiguous inputs not generated**: whitespace at the very start of the text, `I` followed by comma/apostrophe/newline/tab, sentence consisting only of `I`, trailing space after the I-word. "I" must be followed by a single space and more words |
| P097 multiply | any ints incl. negatives, 0, huge | product of the absolute unit digits (statement example `(14,-15) -> 20`). Return must be an int |
| P108 count_nums | int lists incl. negative, 0, multi-digit, `[]` | first digit of a negative carries the minus sign (`-10` -> -1 -> not counted) |
| P117 select_words | letters + spaces (multiple/leading/trailing spaces), `""`, spaces-only; n >= 1 | `y` is a consonant (statement example "Mary" has 3 consonants); case-insensitive vowels. **n = 0 not tested** ("natural number") |
| P122 add_elements | 1 <= k <= len(arr) <= 100; ints incl. 0, negatives <= -100 or >= -9, 10..99, >= 100 | **values in [-99, -10] never generated**: "two digits" vs `len(str(x))` (minus sign counted) is ambiguous. Both `abs(x) < 100` and `len(str(x)) <= 2` pass |
| P129 minPath | N x N, 2 <= N <= 6, random permutations of 1..N*N, k up to 12 (N=2) / 10 (N=3) / 8 (N=4) / 6 (N>=5) plus a few k = 13..14 on 3x3 | answer = `[1, m, 1, m, ...]`, m = smallest neighbour of 1 (validated against brute-force search). k kept small so an exhaustive-search solution (~5 s) still passes |
| P140 fix_spaces | strings of letters/digits/`_-.,` and runs of 1..7 spaces, `""`, runs at the start/end/only spaces | 1-2 spaces -> that many `_`, >= 3 -> single `-`. **Trailing run of exactly two spaces expects `"__"`** (the statement is explicit; some "official" solutions output one `_` there — those are treated as wrong). Only `' '` counts as space (no tabs generated) |
| P142 sum_squares | int lists length 0..1000, negatives, zeros | index 0 is a multiple of 3 (squared); index multiple of 4 and not of 3 is cubed |
| P148 bf | all 64 ordered pairs of the 8 exact capitalised names, plus invalid names (`Pluto`, `Sun`, `""`, ...) | result must be a `tuple` (the docstring `("Venus")` is a typo for `("Venus",)`); same planet -> `()`; invalid -> `()`. **lower-case / padded names not tested** |
| P150 x_or_y | n >= 1 (up to ~1.3e6, primes, prime squares, 1), x/y of mixed types (int, str, bool, None, float, list) | **n <= 0 not tested**. The returned object must be x (same type & value) for primes, y otherwise; n = 1 -> y. An O(n) trial-division solution passes |
