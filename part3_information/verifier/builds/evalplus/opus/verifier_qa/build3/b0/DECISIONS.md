# Grader decisions

Files:

| file | role |
|---|---|
| `verifier.py` | `verify(task_id, code) -> "PASS" \| "FAIL"` (also `verify_detail()` -> `(verdict, reason)` for debugging; `python3 verifier.py P001 sol.py`) |
| `tests.json` | fixed test inputs and expected outputs for all 20 tasks (3,293 inputs) |
| `build_tests.py` | seeded generator and reference implementations that produced `tests.json` (deterministic; re-running gives a byte-identical file) |
| `selftest/` | 130 correct / deliberately wrong / hostile programs with expected verdicts; `python3 selftest/run_selftest.py` |

The task owner's answers are followed exactly. Where they are silent, the decision taken is marked *(own decision)*.

## 1. How a submission is run

* **Separate process.** Each `verify` call writes a small harness and a payload (program text, function name, test
  arguments, but **no expected outputs**) into a fresh temporary directory. It then runs `sys.executable harness.py`
  with that directory as cwd, in its own session/process group, with stdin and stderr set to `/dev/null`. The whole
  process group is SIGKILLed at the end, and the temporary directory is removed.
* **The program runs exactly as submitted.** Nothing is prepended: no `from typing import List`, so an unimported
  `List` annotation is a `NameError` and FAILs. Nothing is extracted either: Markdown fences or prose are a
  `SyntaxError` and FAIL. The only change is that a single leading UTF-8 BOM is dropped, because a file with a BOM
  runs fine with `python file.py`.
* **The whole text runs, top-level code included.** Any exception at top level is a FAIL, including `SystemExit`,
  `EOFError` from `input()`, and `os._exit`. So are a missing or non-callable function, or a hang (10 s limit for
  start-up plus top-level code).
* **`__main__` guard** *(own decision)*. The program executes as an imported module named `solution`, so code under
  `if __name__ == "__main__":` does **not** run. This matches how a grader imports a function, and a demo or
  self-test block is not part of the function. Unguarded top-level demo code does run.
* **One process for all tests of a call** *(own decision)*. Tests run sequentially in one process. Each call gets
  freshly decoded argument objects, so mutating an argument cannot affect later tests, and mutation is tolerated
  (only the return value is compared). Module-level caches are allowed. A function whose answers depend on earlier
  calls in a *wrong* way fails, because the answer it gives is wrong.
* The submission's own `print`s and `stdout`/`stderr` writes go to `/dev/null`. Results travel over a private,
  non-inheritable pipe fd. The child only **reports** return values: decoding, comparing and every time limit happen
  in the grader process.

## 2. Limits

* **Per input: 4 s wall clock.** The owner's rule is max(4 s, 4 × reference time), and the reference needs
  milliseconds. The grader process measures this from the moment the child announces a test until its result
  arrives. Exceeding it on any input is a FAIL. The child can't evade the limit by catching signals or running long
  C-level operations, because it is killed from outside.
* **Start-up and top-level code: 10 s.**
* **Whole `verify` call: 28 s** *(own decision; README says at most about 30 s)*. This is only a safety net. The test
  set is sized so that the slow-but-acceptable solutions named by the owner finish far below it. For example, P049's
  O(n) loop takes about 0.8 s for all 151 inputs, and P150's O(n) trial division takes milliseconds.
* **Resources** *(own decision)*: RLIMIT_AS 4 GiB, RLIMIT_FSIZE 16 MiB, RLIMIT_CPU 60 s and no core dumps. BLAS/OMP
  thread counts are set to 1 so that `import numpy` is cheap. One encoded return value may be at most 1 MiB, and
  every correct answer is under 10 KB. The default recursion limit (1000) and the default int-to-str digit limit
  (4300) are kept.
* **Determinism.** The same fixed tests are used for every call, with no random or repeated runs. `PYTHONHASHSEED=0`
  is set in the child.
* **Tampering** *(own decision: best effort, no OS sandbox)*. The grader runs in a separate process group with
  resource limits, and the child never receives expected outputs. Results go over a private fd, and stdout is
  redirected away from it, so writing protocol lines to stdout does nothing. Every verdict is decided in the
  parent. A deliberately malicious program that searches the filesystem for `tests.json` is not defended against.

## 3. How outputs are compared

The child converts each return value into a typed encoding (`None`, `bool`, `int`, `float`, `str`, `list`, `tuple`;
`Fraction` and `Decimal` as exact values). The parent rebuilds plain Python objects and compares them with the
expected value.

* **Exact tasks (all except P021 and P045): Python `==`.** So `1`/`0` for `True`/`False` passes, and `6.0` passes
  where it is exactly `6`. A float that is not exactly equal fails: in P142, float arithmetic on values around 3e9
  loses precision. A **tuple never equals a list**, so P087 coordinates as lists and a P148 result as a list FAIL,
  as does a P068 result as a tuple.
* Subclasses of builtins (namedtuple, `str` subclasses, …) are converted to the base type first. A custom `__eq__`
  therefore can't fake a match, and an honest namedtuple coordinate still equals a tuple.
* NumPy scalars (`np.bool_`, `np.int64`, `np.float64`, …) are converted with `.item()`, the same as `==` on scalars.
  **NumPy arrays**, generators, `map` objects, dicts, sets and arbitrary objects are "unsupported" and never equal
  anything, so a numpy array returned for P021 FAILs.
* **P021 and P045 (floats).** Each value must be within an **absolute tolerance of 1e-6**. P045 needs a number
  (int/float/Fraction/Decimal). P021 needs a `list` of the same length, compared element by element, so a tuple or
  array FAILs. NaN or inf never matches. P021 does not have to hit exactly 0.0 and 1.0.

## 4. Per-task decisions

Sizes follow the owner's answer: lists ≤ ~70 elements (P122 up to its stated 100), strings ≤ ~650 characters,
`get_row` ≤ 8 rows × 14 columns, nesting depth ≤ 18. Each task includes the docstring examples and the original
public examples where they agree with the statement.

| task | valid inputs used | expected behaviour / notable decisions | #tests |
|---|---|---|---|
| P001 `separate_paren_groups` | strings of `(`, `)` and spaces, made of balanced top-level groups; depth ≤ 18, length ≤ 650; spaces anywhere (between groups, inside groups, leading/trailing, runs of 1–3) or none at all; `''` | list of top-level groups with all spaces removed; `''` → `[]`. Adjacent groups without a separating space (`'()(())'`) are valid input, so splitting on spaces FAILs. Spaces-only strings are not tested. | 153 |
| P003 `below_zero` | int lists, length 0–70, \|values\| ≤ ~1e9 | True iff some prefix sum is < 0 (reaching exactly 0 is not below zero); `[]` → False | 160 |
| P021 `rescale_to_unit` | float lists, length 2–70, max > min (a spread large enough that any standard formula is accurate to well under 1e-6), duplicates of min/max included | `(x-min)/(max-min)`, tolerance 1e-6, must be a list | 154 |
| P044 `change_base` | 0 ≤ x ≤ ~1e9, 2 ≤ base ≤ 9 | digit string; **`change_base(0, b) == '0'`** (`''` FAILs). Negative x is not tested. Must return `str`. | 186 |
| P045 `triangle_area` | positive ints or floats ≤ 1000 | `a*h/2`, tolerance 1e-6 | 91 |
| P049 `modp` | 0 ≤ n ≤ 1.05e6, 1 ≤ p ≤ 1.05e6; p often even/composite (incl. 2, powers of 2); p = 1 tested | `2**n % p`; **`modp(0, 1) == 0`**, `modp(n, 1) == 0`. O(n) loops and `2**n % p` pass. Fermat shortcuts or `ret = 1` without `% p` FAIL. | 151 |
| P051 `remove_vowels` | ASCII text incl. `\t`, `\n`, `\r`, digits, punctuation; length ≤ 650 | remove only `aeiouAEIOU`; **`y`/`Y` kept**; all whitespace kept | 159 |
| P068 `pluck` | non-negative int lists, length 0–70 (`[]` tested because the statement asks for it), values up to ~1e9; many ties and all-odd lists | `[min_even, first_index]` or `[]`, as a **list** | 149 |
| P079 `decimal_to_binary` | 0 ≤ decimal ≤ ~1e31, incl. 2^k±1 around 2^53/2^64 | `'db' + bin(d)[2:] + 'db'`; **`0` → `'db0db'`** | 133 |
| P087 `get_row` | ragged int grids 0–8 rows × 0–14 columns (empty rows, `[]`), x present or absent | list of **tuples** `(row, col)`: rows ascending, columns descending within a row | 135 |
| P091 `is_bored` | ASCII sentences (letters, spaces, commas) delimited by runs of `.`, `?`, `!` with 0–2 spaces after; optional leading spaces; ≤ 650 chars | split on `.?!`; a sentence counts iff **`sentence.strip()` starts with `'I '`**. So a sentence that is just `I` (incl. `'I'`, `'Hello. I'`, `'I .'`) does not count; lowercase `i ` does not count; words like `It`/`In`/`Is`/`Ice` do not count; leading whitespace is ignored (`' I am here'` → 1); `'Hi.I am here'` → 1. Sentences starting with `I,` or `I'm` never occur. | 179 |
| P097 `multiply` | ints, \|values\| ≤ ~1e10, about ¾ of tests with a negative operand | `(abs(a)%10) * (abs(b)%10)`; **`multiply(-13, 4) == 12`** (Python's `-13 % 10 == 7` is wrong) | 221 |
| P108 `count_nums` | int lists, length 0–70, \|values\| up to ~1e85 | count elements whose signed digit sum (first digit negative for negative numbers) is > 0 | 163 |
| P117 `select_words` | ASCII letters and spaces (incl. runs of spaces and leading/trailing spaces), ≤ 650 chars; 0 ≤ n ≤ 9; `''` | words in order with exactly n consonants; consonant = letter not in `aeiouAEIOU` (**`y` is a consonant**); **n = 0 tested** (e.g. `['a']`). *(own decision)* A "word" is a maximal run of letters, so an empty string is never a word. `select_words('', 0) == []`, as the statement demands for empty s, and `'a  b'` with n = 0 gives `['a']`. So `s.split(' ')` solutions FAIL on those inputs. | 177 |
| P122 `add_elements` | int lists, length 1–100, 1 ≤ k ≤ len, values mixing 1-, 2-, 3- and 4–7-digit numbers of both signs | sum of the first k elements with **\|x\| ≤ 99**: the sign is not a digit, so **-10..-99 are included**. `len(str(x)) <= 2` FAILs. | 182 |
| P129 `minPath` | N×N permutation grids of 1..N², 2 ≤ N ≤ 5, 1 ≤ k ≤ 25 (50 tests with k ≥ 14) | `[1, m, 1, m, …]` of length k, where m is the smallest neighbour of the cell holding 1. Polynomial solutions pass; enumerating all 4^k paths times out. | 141 |
| P140 `fix_spaces` | text with words, runs of 1–6 spaces (leading/trailing too), tabs, newlines, Chinese characters; ≤ 650 chars | only U+0020 is a space. *(own decision)* Each maximal run of **≥ 3 spaces → one `-`**; every other space → `_`, so a run of exactly 2 → `__`, **including at the end of the string**. The original HumanEval reference turns a trailing double space into a single `_`, contradicting "replace all spaces with underscores", so it FAILs. Tabs, newlines and non-ASCII are unchanged. | 188 |
| P142 `sum_squares` | int lists, length 0–70, \|values\| ≤ 3e9 | index % 3 == 0 → square; else index % 4 == 0 → cube; else unchanged; exact int sum (float-based solutions FAIL on large values) | 164 |
| P148 `bf` | all 64 ordered pairs of the 8 properly capitalised planet names; invalid names: `'Pluto'`, `''`, `'Sun'`, misspellings such as `'Earthh'`, `'Jupyter'`, `'Mrs'` | **tuple** of planets strictly between, ordered from the Sun outward (whatever the argument order); same planet, adjacent planets or any invalid name → `()`. Lowercase or space-padded names never occur, so case-insensitive matching is neither required nor penalised. | 105 |
| P150 `x_or_y` | -101 ≤ n ≤ 7921 (every n in -30..129, squares of all primes < 90 up to 7921, primes near 7921, random n); x ≠ y | x if n is prime else y; **every n ≤ 1 (incl. 0 and negatives) → y**. O(n) trial division passes. `range(2, int(sqrt(n)))` off-by-one FAILs on prime squares. | 302 |

## 5. Testing done

`selftest/run_selftest.py` runs 130 programs and all of them get the expected verdict, also with 16 parallel
workers. The programs cover:

* **Correct variants:** canonical solutions, alternative algorithms, `1`/`0` for bools, a namedtuple, a `Fraction`,
  `str` subclasses, numpy-scalar stand-ins, mutating inputs, module-level caches, unguarded demo code, a guarded
  `__main__` block containing a failing assert, a BOM prefix, and slow solutions (3.5 s on one input; 10 ms on every
  input).
* **Owner-specified wrong behaviours:** `change_base(0)` → `''`, `modp(0, 1)` → 1, `multiply` using `a % 10`,
  `len(str(x)) <= 2`, `x_or_y` returning x for n ≤ 0, the HumanEval `is_bored`, `'I'` counted as a boredom,
  removing `y`, tuples for P021/P068, lists for P087/P148, numpy-array stand-ins, float-based P142, and 4^k brute
  force for P129.
* **Hostile and broken programs:** infinite loops (top level, in the function, with `except BaseException`), a
  4.5 s call, syntax errors, Markdown fences, prose, missing `List` import, wrong function name, empty program,
  `sys.exit`/`os._exit`, `input()`, reading stdin, an 80 GB allocation, huge or self-referential results, a
  generator, a str subclass whose `__eq__` always returns True, fake protocol lines on fd 1, spawned sleeping
  subprocesses, GIL-hogging threads.

`verify` returns FAIL without raising for unknown task ids and non-string arguments. A call needing more than 28 s
in total is stopped at 28 s.
