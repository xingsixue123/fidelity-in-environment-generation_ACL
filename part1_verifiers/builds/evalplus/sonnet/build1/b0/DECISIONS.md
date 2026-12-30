# DECISIONS — hidden grader for batch_0 (P001 … P150)

Deliverable: `verifier.py` with `verify(task_id, code) -> "PASS" | "FAIL"` (single file, no data files needed).
Self-tests (not needed at grading time): `selftest/` (`run_selftest.py`, `crosscheck.py`, `meta_tests.py`, `solutions.py`).

## How grading works (all tasks)

* Each task has a trusted reference implementation and a deterministic generator (fixed `random.Random` seed per
  task, 85–320 cases: the docstring examples, hand-picked edge cases, random cases). Expected outputs are computed
  by the reference at grading time. Generators only produce inputs that the statement allows (per-task notes below).
* The submission is **never** executed in the grader process. It is written to a fresh temp dir and run by a tiny
  runner script with `sys.executable` in a separate process (own session/process group, stdin/stdout/stderr = /dev/null,
  cwd = empty temp dir, `PYTHONHASHSEED=0`, single-threaded BLAS env vars, rlimits: address space 3 GiB, written
  file size 64 MiB, CPU time). The submission is exec'd under `__name__ == "submission"`, so `if __name__ == "__main__":`
  blocks do not run (a test program/`input()` there cannot break grading). The runner calls the function
  positionally on each case and returns type‑tagged JSON; **all comparing happens in the grader process**.
* Wall-clock timeout for the whole run: 10 s (P049, P150: 15 s; P129: 12 s); the whole process group is killed
  afterwards (also stray children/threads). Typical correct submissions need < 0.1 s. Worst case for `verify` ≈ 12–15 s.
* Failure = any of: syntax/import error, `SystemExit`/crash/`os._exit`, missing function, exception on *any* case
  (the run stops at the first exception), timeout, MemoryError, wrong value, wrong type. Stdout/stderr output is
  ignored (printing does not make a submission fail).
* Comparison is **type-strict**: `bool` ≠ `int`; `list` ≠ `tuple`; `str` must be `str`; a result for an int-valued
  task must be an `int` (not `float`). Floating-point results (P021, P045) are compared with
  `math.isclose(rel_tol=1e-9, abs_tol=1e-9)` and may be `int` or `float`. numpy *scalars* (`np.int64`, `np.bool_`,
  …) are unwrapped with `.item()` (so they count as the Python type); numpy *arrays* are not lists and fail where
  a list is required. (The numpy unwrapping was only exercised with a stub numpy because numpy is not installed
  on the machine I built this on; the code path is `isinstance(o, np.generic) -> o.item()`.)
* A submission that is wrapped in a single markdown code fence (```` ```python … ``` ````) is tolerated: the fence
  lines are stripped. Nothing else is repaired.
* `verify` never raises (any internal error → "FAIL"; set `VERIFIER_DEBUG=1` to re-raise while developing).
  Unknown task id / non-`str` code → "FAIL".
* Sizes: unless the statement gives a bound, inputs stay small (≤ ~600 chars/elements, nesting depth ≤ 150), so that
  plausible per-element recursion is not punished by Python's recursion limit. Exceptions where the statement
  itself gives a bound or an example: P068 (arrays of 10 000, as the constraint says), P049/P150 (loops up to 10^6).
* Principle for ambiguity: if the statement does not pin down the answer for an input (or if the statement and a
  common reading disagree), the input is **not generated** — solutions are neither rewarded nor punished for it.
  If the statement is unambiguous I test it even when a sloppy solution would "usually" get away with it.

## Per task

**P001 `separate_paren_groups`** – input: only `(`, `)` and spaces; non-space chars form concatenated balanced,
non-nested-in-each-other (top-level) groups; arbitrary spaces anywhere (leading/trailing/multiple). Includes `""`
and all-spaces → `[]`. Depth ≤ 150, ≤ ~700 chars for the large case. Output must be a `list` of `str` without spaces.

**P003 `below_zero`** – list of ints (can be empty → `False`). `True` iff some prefix sum is strictly `< 0`
(balance exactly 0 is not below). Must return a real `bool`.

**P021 `rescale_to_unit`** – list of ≥ 2 numbers (ints or floats) that are **not all equal** (max > min; otherwise the
statement's transform is undefined). Inputs are kept well conditioned (max|x| / (max−min) ≤ 2000) so any
algebraically equivalent formula matches to < 1e-9. Must return a `list` (not tuple / ndarray) in input order.

**P044 `change_base`** – `x ≥ 1`, `2 ≤ base ≤ 9`. `x = 0` is **not** tested (a loop-based solution gives `""`, `"0"` is the
mathematical answer; the statement does not say). Returned value must be `str` (no prefix, no leading zeros).

**P045 `triangle_area`** – positive ints/floats; expected `a*h/2` (so odd products must give `.5`; floor division fails).

**P049 `modp`** – `n ≥ 0` (up to 10^6), `p ≥ 2` (`p = 1` not tested: degenerate and loop solutions answer `1`
for `n = 0`). Exact `int`. The docstring example `modp(1101, 101)` already rules out recursion that is linear in `n`.

**P051 `remove_vowels`** – ASCII strings (letters, digits, punctuation, space, `\n`, `\t`), incl. empty. Vowels are
`aeiouAEIOU` (not `y`); everything else, including newlines, is preserved. Non-ASCII/accented vowels are not tested.

**P068 `pluck`** – arrays of non-negative ints. Length 0 is included (statement says empty → `[]` even though the
constraint says ≥ 1) and so are lengths up to 10 000 (statement constraint). Result: a `list` `[value, index]`
(smallest even value, first index among ties; value 0 is a legal answer) or `[]`.

**P079 `decimal_to_binary`** – non-negative ints incl. 0 (→ `"db0db"`) and values up to 2^64. Exactly
`"db" + binary digits + "db"` (no `0b`).

**P087 `get_row`** – `lst` = list of rows (possibly empty rows / empty list) of ints, `x` int. Result must be a `list` of
`(row, col)` **tuples** (the statement says tuples, examples use tuples), rows ascending, columns descending within a row.

**P091 `is_bored`** – count of sentences (delimiters `.` `?` `!`) whose first word is exactly `I`. Generated texts: words
of letters separated by single spaces, a delimiter (`.`, `?`, `!`, `...`, `?!`, `!!`) followed by one space, optional
missing final delimiter, no leading whitespace. Case-sensitive (`i am` / `It` / `Ill` / `bIt` do not count; `I`
elsewhere in a sentence does not count). **Not generated** (ambiguous): a sentence consisting of the lone word `I`
(`"I."`), `I'm`/`I,` style tokens, tabs/newlines, leading whitespace, delimiter without following space.

**P097 `multiply`** – any ints incl. 0 and negatives (unit digit of the absolute value: `multiply(-19, 28) = 72`;
`(a % 10) * (b % 10)` fails). Result `int`.

**P108 `count_nums`** – lists of ints (empty → 0), incl. 0, negatives (first digit signed), values up to 10^15. Result `int`.

**P117 `select_words`** – `s` contains only letters and spaces (incl. empty, and for some cases leading/trailing/
multiple spaces), `n ≥ 1` ("natural number"; `n = 0` is not tested). Vowels `aeiouAEIOU`, everything else
(including `y`) is a consonant. Result `list` of the original words in order.

**P122 `add_elements`** – `1 ≤ len(arr) ≤ 100`, `1 ≤ k ≤ len(arr)`. Elements with `|x| < 100` among `arr[:k]`.
Negative numbers with two digits (−10 … −99) are **not generated**: it is unclear whether the minus sign counts as
a digit (`len(str(x)) <= 2` vs. counting digits). Negatives −1…−9 and ≤ −100 are used (both readings agree), 0 included.

**P129 `minPath`** – N×N grid, 2 ≤ N ≤ 6, a random permutation of 1..N²; k from 1 up to 100 (most cases k ≤ 10, a few
with k = 11…100 on N = 2…5). Expected: `[1, m, 1, m, …]` (m = smallest neighbour of the cell holding 1) — cross-checked
against exhaustive path enumeration in `selftest/crosscheck.py`. The k ≤ 100 cases mean an exponential brute-force
enumeration (correct but infeasible for k ≈ 25+) times out and FAILs; any polynomial/greedy/DP solution passes.

**P140 `fix_spaces`** – strings of letters, digits, `.,;!?_-` and the ASCII space (no tabs/newlines). Every run of ≥ 3
spaces → one `-`; every other space → `_` (a run of 1 or 2 spaces gives that many underscores — including at the
end of the string: `"ab  "` → `"ab__"`). Leading/trailing runs are included.

**P142 `sum_squares`** – lists of ints (empty → 0), 0-based index: `i % 3 == 0` → square; else `i % 4 == 0` → cube; else
unchanged; sum must be an `int`.

**P148 `bf`** – all 64 ordered pairs of the eight planet names plus invalid names (`"Pluto"`, `""`, `"Sun"`, `"Moon"`,
names with extra spaces …). Result must be a `tuple` (empty tuple for invalid names and for adjacent/equal planets), nearest
the sun first. The docstring writes `("Venus")`, which is a bare string in Python; I treat that as a typo for a
one-element tuple because the prose says "return a tuple" / "empty tuple", so the expected value is `("Venus",)` and a bare
string/list fails. Lower-case names (`"earth"`) are not tested (statement doesn't say whether they are "correct").

**P150 `x_or_y`** – `n ≥ 1` (n = 1 → `y`; 0 and negatives are not tested — a very common loop solution returns `x` for
them although they are not prime), n up to 10^6 (trial division over `range(2, n)` is still fast enough),
`x`, `y` distinct ints. Result is exactly `x` or `y` (`int`).

## Known limits / judgement calls worth knowing

* Brute-force-only solutions (P129) and solutions that recurse once per character/element on > ~1000 items
  (P068's 10 000-element constraint, P049's `n = 1101` example) fail on purpose.
* Strict result types (tuple vs list, int vs float, bool vs int) are a deliberate decision; the statements name the types.
* Built and tested with Python 3.10 (3.12 not available locally); the code uses nothing newer than 3.8 features.
