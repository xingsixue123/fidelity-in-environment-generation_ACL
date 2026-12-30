# DECISIONS — hidden grader for P001 … P150

Deliverables in this directory

| file | role |
|---|---|
| `verifier.py` | `verify(task_id, code) -> "PASS" \| "FAIL"` (never raises) |
| `tests.json` | the fixed hidden test set: inputs, expected outputs (typed), reference run time. **Source of truth** at grading time |
| `build_tests.py` | provenance: literal-statement reference implementations, independent cross-check oracles, seeded input generators; writes `tests.json` (re-running on another Python version may reshuffle the random inputs slightly, so ship the committed `tests.json`) |
| `selftest/` | `solutions.py` (≈190 hand-written correct / wrong / pathological submissions), `run_selftest.py`, `check_tests.py` (lints `tests.json` against the owner's constraints and checks all 57 statement examples) |

## 1. Global decisions

**Verdict rule.** PASS only if the program imports cleanly, defines a callable with the task's function name, and every fixed test input returns a value that compares equal to the expected output within its time limit. The first failure ends the run (FAIL). A missing `tests.json`, unknown task id, non-`str` arguments, or any internal error also gives FAIL; nothing is ever raised.

**Execution model.**
* The submission text is written byte-for-byte to `submission.py` in a fresh temp dir (no fence stripping, no prose extraction, no prepended imports) and imported as module `submission` in a separate process (`sys.executable -B`, new session/process group, stdin/stdout/stderr = `/dev/null`, `PYTHONHASHSEED=0`, BLAS/OMP threads = 1, `HOME`/`TMPDIR` = temp dir). The grader process never executes submitted code.
* **Top-level code runs** (prints, helper definitions, imports, extra code are fine). Any exception, `SystemExit`, syntax error, crash, or not finishing within 10 s at import time → FAIL. Markdown fences / surrounding prose are invalid Python → FAIL. `List` used without `from typing import List` → `NameError` at `def` time → FAIL.
* **`if __name__ == "__main__":` blocks do NOT run** (judgment call; the module is imported as `submission`). Rationale: the graded object is the function; demo/doctest/`input()` code under the guard is not part of its contract, and `exec`-style harnesses (HumanEval/EvalPlus) skip it too. Unguarded top-level code does run.
* **One process for all calls** of a verification (judgment call), in a fixed order. State leaking between calls (mutable default arguments, accumulating globals) therefore shows up as wrong answers. Every call gets freshly parsed arguments, so a function that mutates its arguments is tolerated (only the return value is compared).
* The child only ever receives the inputs (one JSON line per call over a private pipe) and returns a tagged encoding of the return value; it never sees the expected outputs. All comparison happens in the parent.

**Comparison.** Python `==` on the decoded values (tags keep `bool/int/float/str/list/tuple/None` apart), so: `1`/`0` for `True`/`False` pass; `6.0` passes where it equals `6` exactly (float-based P142 fails on large inputs because the value is no longer exactly equal); a list where a tuple is expected (P087, P148) and vice versa (P068) FAILs; numpy arrays, generators, sets, dicts, custom objects, `None`, strings instead of numbers all FAIL. numpy *scalars* are unwrapped with `.item()` first (they behave like the Python scalar under `==`); a numpy `ndarray` is never accepted. P021 and P045 use an absolute tolerance of 1e-6 (below).

**Limits.**
* Per input: `max(4 s, 4 × reference time)`; the reference needs milliseconds, so it is 4 s in practice (stored in `tests.json` as `t`).
* Interpreter start + import of the submission: 10 s.
* Hard cap for a whole `verify` call: 25 s (README asks for ≤ ≈30 s). A correct solution needs well under 1 s on every task (slowest legitimate: an O(n) loop for P049 ≈ 0.5 s over all cases), so the cap only matters for slow or hanging code. Typical verify time is 10–50 ms.
* Memory/resources (owner left open): `RLIMIT_DATA` 2 GiB, `RLIMIT_FSIZE` 16 MiB, `RLIMIT_CPU` 90 s, no core files, child dies with the grader (`PR_SET_PDEATHSIG`), whole process group SIGKILLed after every verification, temp dir removed. A solution that needs more than 2 GiB or writes > 16 MiB to one file fails. Not limited: process count, network (no OS sandbox is available).
* Tampering protection (owner left open): best-effort only — separate process and process group, expected values never sent to the child, isolated cwd/HOME/TMPDIR, no grader modules on the child's `sys.path`. No chroot/seccomp/namespace sandbox; a deliberately malicious submission could still read `tests.json` or signal the grader. Judged acceptable for model-written code.
* Determinism: one run per submission, fixed inputs, fixed `PYTHONHASHSEED=0`; no random tests, no repeated runs.

**Tests.** 52–159 cases per task (20 tasks, ≈1 700 inputs), all inside the domains the owner described: lists ≤ 70 elements (grids ≤ 8×14), strings ≤ 650 chars, parenthesis depth ≤ 18, integer magnitudes up to 1e9 (P003), ≈1e31 (P079), 1e10 (P097), 3e9 (P142), ≈1e85 (P108), n, p ≤ 1.05e6 (P049), N = 2..5 and k ≤ 25 (P129), −101 ≤ n ≤ 7921 (P150). Every statement example is part of the set. Each case = handwritten edge cases first, then seeded random cases. Expected values come from reference implementations of the **literal statement** (not the original benchmark's quirks); the harder ones are cross-checked at build time by a second, independently written oracle.

## 2. Per-task decisions

**P001 separate_paren_groups.** Valid input: only `(`, `)`, U+0020; balanced; ≥ 0 top-level groups. Output: list of top-level groups, spaces removed, in order. `''` → `[]` is tested; a spaces-only string is *not* tested. Depth up to 18, random spacing incl. leading/trailing/multiple spaces. Tuple/other return type FAILs.

**P003 below_zero.** Balance starts at 0; True iff the running balance is ever `< 0` (exactly 0 is not below). Includes `[]`, dips only at the last element, exact-zero touches, ±1e9 operations. `1`/`0` accepted.

**P021 rescale_to_unit.** Inputs: ≥ 2 floats with min ≠ max (spread ≥ 0.05, magnitude ≤ ~3000). Expected `(x-min)/(max-min)`. Must be a **list** of the same length; each element a real number within 1e-6 absolute (min/max need not be exactly 0.0/1.0). Tuple, numpy array, generator → FAIL. Unsorted, duplicated extremes, negatives, lengths 2..70.

**P044 change_base.** `x ≥ 0` (negative never tested), base 2..9. Returns `str`; `x = 0` → `'0'` (`''` FAILs). x from 0 up to 1e18, powers of the base ± 1. Returning int FAILs.

**P045 triangle_area.** `a*h/2`, positive ints and floats (a·h ≤ ~1e7). Any real number within 1e-6 absolute. Integer division (`//`) fails on odd products; non-numbers FAIL.

**P049 modp.** `pow(2, n, p)` with n ≥ 0, p ≥ 1, both ≤ 1 050 000. p is often even/composite, includes p = 1 (result 0 for every n, incl. `modp(0, 1) == 0`), p = 2, powers of two, primes; 21 cases have n > 400 000 (an O(n) loop is fine, fast exponentiation is not required; naive recursion / float powers fail).

**P051 remove_vowels.** Remove exactly `aeiouAEIOU`; everything else is kept (`y`/`Y`, digits, punctuation, spaces, `\t`, `\n`, `\r`). ASCII-only inputs ≤ 650 chars; includes `''`, `'ybcd'`, whitespace-heavy strings.

**P068 pluck.** Non-negative ints, list length 0..70 (empty list is tested because the statement defines the result `[]`). Result `[value, index]` as a **list** for the smallest even value (0 is even), first index among ties; `[]` if no even. Tuples FAIL.

**P079 decimal_to_binary.** `'db' + bin(n)[2:] + 'db'` for n ≥ 0 up to ≈1e31; `decimal_to_binary(0) == 'db0db'` is tested; float-based conversions lose precision and fail.

**P087 get_row.** Rows may be empty / ragged, ≤ 8 rows × ≤ 14 columns, int entries. Result: list of `(row, col)` **tuples**, rows ascending, columns descending inside a row. Lists instead of tuples FAIL. `[]` / `[[]]` / not-found tested.

**P091 is_bored.** Sentences are split at `.`, `?`, `!`. After stripping surrounding whitespace a sentence counts iff it starts with a capital `I` followed by a space. Therefore: `'I'` alone (also `'I.'`) → 0; lowercase `'i am'` → 0; words merely starting with I (`It`, `Ice`, `Idea`, …) → 0; ` I am here` (leading space at string start) → 1; `Hi.I am here` (no space after the delimiter) → 1; empty sentences (`...`, `?!`) are ignored. Sentences of the form `I,…` / `I'm…` and any tab/newline are never generated. ASCII only, ≤ 650 chars.

**P097 multiply.** Product of the decimal last digits ignoring the sign (`multiply(-13, 4) == 12`, Python's `-13 % 10 == 7` is wrong). Magnitudes up to 1e10, both signs, zeros, multiples of 10. Includes `multiply(14, -15) == 20`.

**P108 count_nums.** Count elements whose signed digit sum is > 0, the first digit of a negative number carrying the minus (`-1`, `-10`, `-11` → no; `-12`, `-19` → yes; `0` → no). Magnitudes up to ≈1e85, lists 0..70 long.

**P117 select_words.** Words (maximal runs of letters, separated by U+0020) with exactly n consonants; consonant = any ASCII letter not in `aeiouAEIOU` (so `y` is a consonant); original order, duplicates kept. `s = ''` → `[]`. **n = 0 is tested** (e.g. `('a', 0)` → `['a']`). Multiple/leading/trailing spaces appear only with n ≥ 1; for n = 0 only single-spaced strings are used, because `s.split(' ')` would produce `''` "words" with zero consonants and the statement does not say whether an empty string is a word.

**P122 add_elements.** Sum of `arr[:k]` entries that have at most two digits; the sign is not a digit, so −10..−99 count (−100 and 100 do not; 0..9 and −9..−1 do). Many cases with values in −10..−99 and at the 99/100 boundaries; 1 ≤ k ≤ len(arr) ≤ 70. Original reference's `len(str(x)) <= 2` FAILs.

**P129 minPath.** Grids N×N, N = 2..5, a permutation of 1..N²; k = 1..25 (also k > N²). Expected = lexicographically smallest value list of a length-k walk (computed by DP, cross-checked against the closed form `1, m, 1, m, …`). Result must be a **list**. Brute force over 4^k walks times out (4 s) → FAIL; polynomial/greedy solutions pass.

**P140 fix_spaces.** Only U+0020 is a space. Every maximal run of spaces of length 1–2 becomes that many `_`; a run of ≥ 3 becomes a single `-`; this holds at the start, middle and **end** of the string (the original benchmark reference mishandles trailing runs; the literal statement is enforced). Tabs, newlines, `\r`, Chinese characters and everything else are untouched and are *not* treated as spaces. Strings ≤ 650 chars.

**P142 sum_squares.** Index % 3 == 0 → square; else index % 4 == 0 → cube; else unchanged; return the exact integer sum (`[]` → 0). Values up to ±3e9 so float arithmetic is inexact and FAILs; 6.0 == 6 passes where exact. Lists 0..70 long.

**P148 bf.** Planets in order Mercury … Neptune. Return a **tuple** of the planets strictly between the two (either argument order), nearest to the Sun first; equal or adjacent planets → `()`. Any name that is not exactly one of the eight (`Pluto`, `''`, misspellings, `Mars!`, …) → `()`. All 64 ordered valid pairs are tested. Lowercase and space-padded names are never tested. The docstring example `("Venus")` is read as the one-element tuple `('Venus',)` (the text says "tuple"); a bare string or a list FAILs.

**P150 x_or_y.** Return `x` if n is prime else `y`; n in −101..7921 (n ≤ 0 and n = 1 → `y`, includes −101 … 1, squares of primes, primes close to 7919, 7921 = 89²). x, y random ints incl. 0 (an `n and x or y` idiom fails).

## 3. Verified behaviour (selftest)

`python3 selftest/run_selftest.py` — 188 submissions (several correct implementations per task, 3–7 deliberately wrong ones per task targeting the pitfalls above, plus robustness cases: syntax error, fenced code, prose, missing/non-callable function, top-level exception / `sys.exit` / `input()` / infinite loop, infinite loop or sleep in the function, memory hog, `os._exit`, runaway recursion, state leak between calls, missing `List` import, stdout/stderr flooding, input mutation, `__main__` block with a failing assert). All get the intended verdict; `python3 selftest/check_tests.py` lints the data and the examples. Also checked: no leftover temp dirs/processes, child dies when the grader is SIGKILLed, 12 concurrent `verify` calls, NUL bytes / lone surrogates in code, huge / cyclic / 5000-digit return values.

Not exercised locally: the dev machine has Python 3.10 and no numpy (the grader runs 3.12 + numpy). The code uses nothing version-specific; the numpy-scalar unwrapping path was tested with a stand-in class, and the 2 GiB `RLIMIT_DATA` was chosen well above what `import numpy` needs (BLAS threads are pinned to 1).
