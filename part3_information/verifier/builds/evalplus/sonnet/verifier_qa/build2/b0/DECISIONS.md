# DECISIONS — hidden grader for P001 … P150

Deliverable: `verifier.py` → `verify(task_id, code) -> "PASS" | "FAIL"` (never raises; every internal problem is a FAIL).
`VERIFIER_DEBUG=1` prints the reason of each verdict to stderr; `verify_with_reason()` returns `(verdict, reason)`.
Self-test material (correct programs, deliberately wrong programs, harness stress cases): `selftest/`
(`python3 selftest/run_selftest.py [-v] [P0xx ...]`).
"Qn" below = the task owner's answer number n; "(judgement)" = the owner left it open and I decided.

## 1. How a verdict is produced

* Reference implementations, the fixed test inputs and the expected outputs live **only in the grader process**.
  Each `verify` call builds the (deterministic, seeded `random.Random`, independent of hash seed / run) test list of
  the task, computes the expected values with the reference, then starts **one worker subprocess**
  (`sys.executable -B -s -c <worker>`) that executes the submitted text and answers one request per test input.
* The worker only receives inputs and returns a **type-tagged JSON rendering** of the returned value
  (None/bool/int/float/str/list/tuple; numpy scalars → int/float/bool; anything else → "other" and never equals
  anything). Nothing from the worker is unpickled/evaluated; objects with a lying `__eq__`, int/str/list subclasses with
  custom `__eq__`, numpy arrays, generators, sets, dicts etc. cannot fool the comparison.
* Comparison (Q4): Python `==` on the rebuilt values. So `1/0` for `True/False` passes, `6.0` passes where it equals `6`,
  a list never equals a tuple (P087 coordinates, P148 result), a tuple/ndarray/generator for P021 fails.
  P021 (list) and P045 (scalar): absolute tolerance 1e-6 per value, list must be a real `list` of the same length (Q5);
  min/max need not map to exactly 0.0/1.0.
* Only the **return value** is compared; mutating the arguments is tolerated (Q19) — every call gets freshly
  deserialised arguments.
* Fixed inputs, nothing else tested, no random re-runs (Q18). `PYTHONHASHSEED=0` in the worker so that set/dict-order
  dependent code behaves identically on every verification.
* Early exit at the first wrong answer / exception / timeout.

### Execution model
* The source is used **exactly as submitted** (Q3, Q16): nothing is prepended (a missing `from typing import List`
  → `NameError` at definition time → FAIL), no Markdown/prose extraction (fenced or prose-wrapped code is a
  `SyntaxError` → FAIL). Non-`str` code, source with NUL bytes / lone surrogates → FAIL.
* The whole program is run top-level included, as a program: `__name__ == "__main__"` (Q15 + judgement). So a
  `if __name__ == "__main__":` block **does run**; an exception/failed assert/`sys.exit(non-zero)`/hang/`input()` (stdin is
  `/dev/null` → `EOFError`) there is a FAIL. `sys.exit(0)`/`SystemExit(None)` is tolerated. stdout/stderr are discarded
  (printing is harmless). `sys.argv == ["solution.py"]`.
* The function is looked up by the task's name after the program ran (the last binding counts) and called positionally.
* **One worker process for all inputs of a task** (judgement, Q20): faster and it also exposes state leaking between
  calls (memo/mutable-default bugs), which a correct pure function does not have.

### Limits (Q6, Q17 judgement)
* Per input: `max(4 s, 4 × reference time)`; the references take microseconds–milliseconds, so 4 s in practice.
  Slow-but-correct solutions pass if every input is inside the limit (O(n²) is fine on these sizes; brute-forcing
  4^k paths in P129 is not).
* Loading the program (interpreter start + top-level code, e.g. `import numpy`): 10 s.
* Whole `verify` call: 27 s hard cap (README: ≤ ~30 s) → FAIL; with the sizes below no sensible solution comes near it
  (typical call: 0.02–0.2 s, the longest legitimate one, P049 with O(n) loops on n ≈ 10⁶, is well under 3 s).
* Worker resource limits: address space 4 GiB (a numpy import fits comfortably; `bytearray(40 GiB)` → MemoryError → FAIL),
  CPU 40 s, files written ≤ 1 MiB, ≤ 256 fds, no core dumps, recursion limit 3000 (a little above CPython's 1000 so
  recursive solutions over a 650-char string are not penalised), BLAS/OMP threads = 1, replies > 4 MiB → FAIL.
  The worker runs in its own session; the whole process group is SIGKILLed at the end (also on timeout), the private
  temp directory (worker cwd/TMPDIR) is removed.

### Tamper protection (Q21 judgement: best effort, not an OS sandbox)
Expected values never enter the worker. Additionally the worker has a minimal environment (no PYTHONPATH, HOME/TMPDIR =
private dir), cwd = private empty dir, and a `sys.addaudithook` guard that raises `PermissionError` for: reading
`verifier.py` (and its `.pyc`), any `/proc/<other pid>/…` and `/proc/self/{fd,mem,environ,…}`, writing outside the
private dir (`/dev/null` allowed), process creation (`subprocess`, `os.system/exec*/fork*/spawn*`), `os.kill`,
sockets, file removal/rename outside the private dir. Verified in `selftest/cases_c.py`. A determined attacker with
native code (ctypes) is out of scope.

## 2. Deliberate deviations from the original benchmark references (literal statement wins, Q1/Q7/Q11/Q12/Q14)

| Task | literal behaviour enforced (original reference differs) |
|---|---|
| P044 | `change_base(0, b) == '0'` (`''` FAILs) |
| P049 | `2^n mod p` literally: `modp(0, 1) == 0`, `modp(n, 1) == 0` (a loop starting at `r = 1` FAILs) |
| P091 | a sentence counts iff after stripping whitespace it starts with `"I "` (`"I"` alone, `"i am"`, `"Ice…"` do not count; `"I "`+delimiter = `"I"` does not count; leading whitespace at the start of the string and no space after the delimiter (`"Hi.I am here"`) are fine) |
| P097 | decimal unit digit of the absolute value: `multiply(-13, 4) == 12` (Python `-13 % 10 == 7` FAILs) |
| P122 | the sign is not a digit: −10…−99 count as two-digit numbers and are summed (`len(str(x)) <= 2` FAILs) |
| P140 | runs of ≥3 spaces → one `-`, runs of 1–2 spaces → `_` per space, **also at the end of the string** (the original reference turns a trailing run of exactly two spaces into a single `_`; literal reading says `__`, so that quirk FAILs) |
| P150 | every `n <= 0` (and `n == 1`) is not prime → `y` |

## 3. Per task: valid inputs tested / what FAILs

Test counts are the number of fixed inputs (hand-picked edge cases first, then seeded random ones).
Sizes follow Q22: lists ≤ ~70 elements, strings ≤ ~650 chars, only U+0020 is a space (Q23).

* **P001 separate_paren_groups** (54): `''` (Q24, `[]`), docstring example, `()()()` without spaces, spaces
  anywhere/leading/trailing, random balanced strings up to ~650 chars, nesting depth up to 18 (also with spaces).
  Spaces-only strings and unbalanced input are not tested. Result must be a `list` of `str`.
* **P003 below_zero** (62): `[]`, balance touching exactly 0 (→ False), dipping only on the very last operation, first
  operation negative, ints up to ±10⁹, up to 70 operations. 1/0 accepted for True/False; `None` is not False.
* **P021 rescale_to_unit** (58): 2–70 numbers, ints and floats (magnitudes 10⁰…10⁴, narrow ranges, negatives, duplicates),
  never all-equal (min == max has no valid answer). Tolerance 1e-6 per element; exact `list` type.
* **P044 change_base** (318): x ≥ 0 (negative never), base 2…9 (all bases for x = 0…13), exact powers of the base
  ±1 up to base¹³ (breaks `log`-based digit counts), random up to 10⁹, ten values in 10¹²…10¹⁸. Output must be the `str`.
* **P045 triangle_area** (80): positive ints (≤ 10⁶, odd products included → `//2` FAILs) and floats (≤ 10⁴); 1e-6
  absolute tolerance; result must be a number.
* **P049 modp** (147): `0 ≤ n ≤ 1.05·10⁶`, `1 ≤ p ≤ 1.05·10⁶` (Q8/Q9): n = 0, p = 1, p = 2, even/composite p, p = 2²⁰,
  eleven inputs with n ≈ 5·10⁵…1.05·10⁶ (an O(n) loop or `2**n % p` is fine; floats / `2.0**n` overflow → FAIL).
* **P051 remove_vowels** (55): removes `aeiouAEIOU` only; `y/Y` kept (Q25); tabs, newlines, `\r` inside the text kept (Q23);
  ASCII only, up to ~650 chars; `''`.
* **P068 pluck** (55): non-negative ints up to 10⁹, `[]`, no even values, 0 as the minimum even (falsy-zero bugs),
  repeated minimum (smallest index), up to 70 elements. Returns a `list` (`[]` when nothing qualifies; a tuple/`None` FAILs).
* **P079 decimal_to_binary** (55): `0 → 'db0db'` (Q26), powers of two ±1, values up to ~10³¹ (float-based code FAILs).
* **P087 get_row** (62): `[]`, empty rows, ragged rows, ≤ 8 rows × ≤ 14 columns, x absent/present many times; result must
  be a list of **tuples**, columns descending inside a row (Q4: `[row, col]` lists FAIL).
* **P091 is_bored** (87): see §2; `"I,"` / `"I'm"` sentence starts are never generated (Q2); only `. ? !` delimiters,
  repeated delimiters, double spaces, strings up to 650 chars.
* **P097 multiply** (150): all 100 unit-digit pairs with random signs, zeros, ±10¹⁰, the docstring examples, `(-13, 4)`.
* **P108 count_nums** (65): `[]`, single/multi-digit negatives (−10, −19, −91, −100, −101 …), zero, ints up to ~10⁸⁵.
* **P117 select_words** (79): n = 0 included (`('a', 0) → ['a']`, `('', 0) → []`), `y` is a consonant, upper/lower case
  vowels, letters+single spaces. Extra/leading/trailing spaces are only used with n > 0 (an empty "word" from `split(' ')`
  would otherwise be an ambiguous n = 0 match; empty strings are not words).
* **P122 add_elements** (64): arrays of 1…70 ints, k in 1…len, many elements in −99…−10 among the first k, ±99/±100
  boundaries, values up to 10⁶ (inputs that violate 1 ≤ k ≤ len are not generated).
* **P129 minPath** (51): N = 2…5 (permutations of 1…N²), k = 1…25 (k = 25 on every N), docstring examples.
  Reference = `[1, m, 1, m, …]` (m = smallest neighbour of 1), cross-checked against exhaustive search (2400 grids/k).
  Brute force over 4^k paths exceeds the 4 s limit → FAIL.
* **P140 fix_spaces** (88): runs of 1–7 spaces at the start/middle/end (incl. trailing 2 and 3+), spaces-only strings,
  tabs, newlines, Chinese characters, `_` and `-` inside the text (all must stay unchanged), up to ~650 chars.
* **P142 sum_squares** (53): `[]`, docstring examples, indexes 0, 3, 4, 8, 12 (12 is a multiple of both → square), values up
  to ±3·10⁹ (cubes ≈ 2.7·10²⁸: float or int64 arithmetic FAILs; an exactly-equal float result passes).
* **P148 bf** (85): all 64 ordered pairs of the eight planets (equal names → `()`, reversed order handled), plus invalid
  names (`Pluto`, `''`, misspellings) → `()`. Lowercase/space-padded names are never tested (Q28). The result is a
  `tuple` (a list FAILs). The docstring's `("Venus")` is read as the 1-tuple `('Venus',)`; a bare string FAILs.
* **P150 x_or_y** (325): every n in −101…130, squares of primes up to 89² = 7921, primes near 7921, random n ≤ 7921
  (O(n) trial division fine), x ≠ y ints incl. negatives/zero; returns exactly x or y.

## 4. Known limits of this grader / things I could not verify
* Developed and tested with Python 3.10 (no 3.12 and no numpy in my sandbox); the code uses only features present in
  3.10–3.12. The numpy-specific branches (numpy scalar → int/float/bool, ndarray → FAIL) were exercised with a stub
  `numpy` module, not the real package; `import numpy` under the 4 GiB address-space limit and the audit-hook guard is
  expected to work but untested.
* Untested (not in the owner's scope): non-ASCII letters / non-breaking spaces, P091 `"I,"`/`"I'm"`, P001 spaces-only,
  P148 lowercase names, negative `x` in P044, P021 with all-equal elements.
* The 27 s global cap can turn "every input just under 4 s" into a FAIL; irrelevant for sensible solutions.
