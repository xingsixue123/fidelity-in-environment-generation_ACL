# DECISIONS — hidden grader for P001 … P150

Deliverable: `verifier.py` (`verify(task_id, code) -> "PASS" | "FAIL"`). Everything (reference implementations,
test-input generators, comparison rules, subprocess runner) lives in that one file; there are no data files.
`verify_detail(task_id, code)` returns `(verdict, reason)` for debugging, and
`python verifier.py P001 solution.py` prints it. `selftest/` holds my own correct and wrong programs and checks
(not needed at grading time).

The task owner's answers (29 questions) are binding. They are marked **[Q#]** below. Where the owner left a point open
I decided myself; those are marked **(judgment)**.

## 1. How a submission is run

* The submitted text is written *unchanged* to a scratch file (no fence stripping, no prepended `from typing import List`,
  no wrapping) **[Q3, Q16]**. Markdown fences / prose around the code are a SyntaxError → FAIL. A missing
  `from typing import List` is a NameError at `def` time → FAIL.
* One subprocess per `verify` call: `sys.executable -s -B runner.py …`, stdin/stdout/stderr = /dev/null (prints, `input()`
  EOF, stderr noise are harmless), own session/process group (killed with `SIGKILL` at the end, so forked children and threads
  cannot survive), empty scratch cwd, `HOME`/`TMPDIR` pointing into the scratch dir, minimal environment,
  `PYTHONHASHSEED=0`, BLAS/OpenMP thread counts = 1. Third-party packages (numpy) stay importable because the parent's
  site-packages directories are passed via `PYTHONPATH`; the directory of `verifier.py` and the scratch control dir are *not*
  importable from the submission.
* Inside the subprocess the whole program text is compiled and executed top-level included, as a module named `solution`
  **[Q15]**: any exception (including `SystemExit`, `input()` on empty stdin, failing top-level asserts) → FAIL.
  **(judgment)** The module's `__name__` is `"solution"`, so an `if __name__ == "__main__":` block is *not* run: such blocks are
  demo/CLI code, not part of the function, and running them would FAIL correct functions (e.g. a demo that calls `input()` or reads
  `sys.argv`). Everything outside the guard runs.
* The function is looked up by name in the module namespace and called **positionally**. A missing or non-callable name → FAIL.
* **(judgment) Process model [Q20]:** all inputs of a task are run in the *same* process, in order. State leaking between calls
  (mutable default arguments, global accumulators…) therefore produces wrong answers on later inputs → FAIL, which is what a
  correct function must not do. Fresh argument objects are decoded for every call, and mutating the arguments is tolerated
  **[Q19]** (only the return value is looked at). The runner only ever sees *inputs*; expected outputs stay in the parent
  process, which compares the (encoded) return values. Results travel over a private pipe with a random nonce, one JSON line per
  call, so printing or writing to stdout cannot disturb the protocol.
* **Time limits [Q6]:** every input has its own limit `max(4 s, 4 × reference time)`; the reference needs microseconds, so it is
  4 s per input, measured by the parent (an input that takes longer → the whole process group is killed → FAIL). Loading the
  submission (interpreter start + top-level code, e.g. `import numpy`) gets 10 s. The whole call is capped at 24 s
  (`verify` therefore never needs more than ~25 s). Normal solutions take well under a second (P049 O(n) loops ≈ 0.4 s).
  Slow-but-correct solutions pass if every input finishes within its limit; exponential brute force (minPath over 4^k paths) does not.
* **(judgment) Resource limits [Q17]:** `RLIMIT_AS` 4 GiB (MemoryError → FAIL), `RLIMIT_FSIZE` 16 MB, `RLIMIT_CORE` 0,
  `RLIMIT_CPU` 26 s, output of one call ≤ 16 MB. I did not set `RLIMIT_NPROC` (it is per user, so it could hurt other jobs).
* **(judgment) Tampering [Q21]:** best effort only. The submission never receives expected outputs and cannot import the grader
  (not on `sys.path`); it runs in a scratch dir with a private HOME/TMPDIR; results must carry a random nonce; `sys.exit`,
  `os._exit`, crashes, missing results, extra/garbled lines all end in FAIL; the process group is always killed. There is no
  OS-level sandbox (a malicious program that deliberately targets the grader could still e.g. signal its parent). That would need
  namespaces/seccomp, which I judged out of scope for model-written solutions.
* **Fixed tests [Q18]:** the inputs are generated from fixed seeds with `random.Random(seed)` inside `verifier.py`; every call
  tests exactly the same inputs, once, with one hash seed. Nothing random happens at grading time.
* Output comparison: the return value is encoded in the subprocess as JSON with exact type tags (`None`, bool, int, float, str,
  list, tuple; numpy scalars are converted to their Python value; *anything else* — numpy arrays, sets, dicts, generators,
  custom objects — is encoded as "other" and never equals anything) and compared with Python `==` **[Q4]**:
  `1`/`0` for `True`/`False` pass; `6.0` passes for `6`; a list never equals a tuple (so lists instead of tuples in P087/P148
  FAIL); tuple/ndarray for P021 FAIL; `str` vs `int` (P044/P079) FAIL. P021/P045 use the tolerance rule of **[Q5]** (below).

## 2. Per-task decisions

Sizes follow **[Q22]** (lists ≤ 70 elements, strings ≤ 650 characters, nesting ≤ 18) and every generated input is checked against
the owner's bounds by `selftest/check_cases.py`. "Reference" = my own implementation of the literal statement, cross-checked
against independent brute-force versions and against a second, blind implementation written from the statements.

* **P001 separate_paren_groups** (74 inputs). Reference: scan, drop U+0020, cut at depth 0. Inputs: only `(`, `)`, space; the empty
  string (must give `[]`) **[Q24]**; adjacent groups without spaces; spaces anywhere/leading/trailing; nesting depth up to 18;
  up to ~650 chars. A spaces-only string is *not* tested **[Q24]**. Result must be a list of str.
* **P003 below_zero** (76). True iff a running balance is ever `< 0` (0 is not below zero; the last and the first operation count;
  recovering later does not matter). Values |v| ≤ 1e9 **[Q22]**; empty list → False. Truthy/falsy ints are accepted via `==` **[Q4]**.
* **P021 rescale_to_unit** (54). `(x-min)/(max-min)`. At least two elements, never all equal (no valid answer exists), mixture
  of float and int lists, ranges chosen so a different but correct float formula stays far inside the tolerance. Compared element by
  element, lists of equal length, absolute tolerance 1e-6 **[Q5]**; exact 0.0/1.0 is not required. Output must be a `list`.
* **P044 change_base** (209). Digits of non-negative x in base 2…9, returned as `str`; `change_base(0, b) == '0'` ('' FAILs)
  **[Q7]**; negative x and bases outside 2…9 never tested. Includes every `b^k`, `b^k±1` (log-based digit counting breaks there),
  x up to 1e18.
* **P045 triangle_area** (62). `a*h/2`; positive ints and floats (odd×odd products to catch `//`). Absolute tolerance 1e-6 **[Q5]**;
  the result must be a number (not a list/string).
* **P049 modp** (90). `pow(2, n, p)`; n, p ≤ 1.05e6 **[Q8]**; p often composite/even, p = 2 and p = 1 included (`modp(n,1) == 0`,
  including `modp(0,1) == 0`) **[Q9]**; n = 0 included; ~14 inputs with n between 3e5 and 1.05e6 (an O(n) loop needs ≈ 0.4 s in
  total; fast exponentiation not required). A doubling loop *without* reducing mod p is O(n²) bit operations and times out at
  n ≈ 1e6 (≈ 8 s) → FAIL.
* **P051 remove_vowels** (63). Remove only ASCII `aeiouAEIOU`; `y/Y` kept **[Q25]**; tabs, `\n`, `\r`, spaces and punctuation kept
  **[Q23]**; ASCII only; ≤ 650 chars.
* **P068 pluck** (65). Smallest even value (0 is even), first index among ties, `[]` if none or if the list is empty (the statement's
  Example 3 contradicts "length ≥ 1", so `[]` is tested). Result must be a *list* `[value, index]`. Lists ≤ 70 elements, non-negative
  ints up to 1e9 (the statement allows 10000 elements, but the owner states sizes are small **[Q22]**).
* **P079 decimal_to_binary** (74). `'db' + bin(n)[2:] + 'db'`, `0 → 'db0db'` **[Q26]**; non-negative ints up to 1e31 (powers of two
  ±1 around 2^31…2^100), so float-based conversion fails.
* **P087 get_row** (69). `[(row, col)…]` ordered by row ascending, column descending; **tuples** (lists FAIL) **[Q4]**; empty
  grid, empty rows, ragged rows, ≤ 8 rows × ≤ 14 columns, x present/absent, many duplicates.
* **P091 is_bored** (88). Split on `.`, `?`, `!`; a sentence counts iff after stripping surrounding whitespace it starts with
  `'I '` **[Q2]**: `"I"` alone → 0, lowercase `"i am"` → 0, `"It"`, `"Island"`, `"In"` → 0; leading whitespace of the whole string is
  ignored (`" I am here"` → 1) and no space is needed after a delimiter (`"Hi.I am here"` → 1) **[Q10]**. Sentences starting `I,`
  or `I'` are never generated **[Q2]**. **(judgment)** A sentence that is `I` followed only by blanks (e.g. `"I . I am"`) is ambiguous
  between "strip both sides" and "strip leading only", so it is *not* generated. ASCII, only U+0020 whitespace **[Q23]**.
* **P097 multiply** (77). `(|a| % 10) * (|b| % 10)` **[Q11]**: `multiply(-13, 4) == 12`, `multiply(14, -15) == 20`, both negative,
  zero, values up to 1e10 in magnitude. Python's `-13 % 10 == 7` is *wrong* here and FAILs.
* **P108 count_nums** (64). Signed digit sum (first digit of a negative number is negative) `> 0`; `0`, `-1`, `-10`, `-11` do
  not count; integers up to ~85 digits (float/`int64` tricks fail); ≤ 70 elements; empty list → 0.
* **P117 select_words** (88). Words = maximal runs of letters separated by spaces (empty strings are not words, so repeated /
  leading / trailing spaces are tested and `s.split(' ')` fails for n = 0); consonant = any letter not in `aeiouAEIOU`, so `y/Y`
  is a consonant and uppercase counts; `n = 0` is tested (`"a"`, `n=0` → `['a']`) **[Q27]**; empty / spaces-only `s` → `[]`.
  Result must be a list in string order.
* **P122 add_elements** (64). Sum of `arr[:k]` entries with `|x| < 100`, i.e. −99…99 inclusive; −10…−99 are two-digit numbers and
  *are* summed **[Q12]**; −100 and 100 are excluded; many inputs with −10…−99 inside the first k; `1 ≤ k ≤ len ≤ 70`.
* **P129 minPath** (99). Reference: the minimum path is `[1, m, 1, m, …]` (m = smallest neighbour of the cell holding 1); checked
  against an exhaustive search for small k and against a polynomial DP on all graded inputs. N = 2…5, k = 1…25 (k may exceed
  N²) **[Q13]**; 1 in corners/edges/interior. Exhaustive 4^k search times out → FAIL.
* **P140 fix_spaces** (90). Every U+0020 → `_`, a run of ≥ 3 spaces → one `-` (runs of exactly 2 stay `__`), also for leading /
  trailing runs; tabs, newlines, `\r` and non-ASCII (Chinese) characters are left unchanged and break runs **[Q23]**. No NBSP /
  U+3000 inputs.
* **P142 sum_squares** (67). Exact integer arithmetic: index%3==0 → square, else index%4==0 → cube, else unchanged; entries up
  to ±3e9 **[Q22]**, so float-based solutions (cubes beyond 2^53) FAIL while an exactly equal float result (`6.0`) passes **[Q4]**;
  empty list → 0; index 0 is squared, not cubed.
* **P148 bf** (89). All 64 ordered pairs of the eight names plus invalid ones (`Pluto`, `''`, misspellings, `Sun`, `Moon`, …). Result is
  always a **tuple** of the planets strictly between, ordered by distance from the Sun regardless of argument order; `()` for an invalid
  name, equal planets or neighbours. The docstring's `("Venus")` is a plain string in Python, but the statement says "tuple", so the
  expected value is `('Venus',)` (a bare `'Venus'` or a list FAILs). Lower-case or space-padded valid names are never tested **[Q28]**.
* **P150 x_or_y** (171). `x` iff n is prime; `n ≤ 1` (including 0 and all negatives down to −101) → `y` **[Q14]**; n ≤ 7921 **[Q29]**
  (7919 prime, 7921 = 89², squares of primes, 1, 2, 3, 4); x, y are ints, x ≠ y.

## 3. Things verified before finishing

* `selftest/run_selftest.py`: 201 programs (correct ones in several styles, and wrong ones such as off-by-one, wrong type, original-benchmark
  quirks the owner overruled, float-based, brute force, tuple/list mix-ups) — every verdict as intended.
* `selftest/infra_tests.py`: crashes, `sys.exit`/`os._exit`, infinite loops/sleep (top-level and in the function), memory bombs, recursion,
  output floods, markdown fences, BOM/CRLF, NUL bytes, state leaking between calls, forked children left behind, numpy-like return types, etc.
* `selftest/check_cases.py`: docstring examples against the references, brute-force cross-checks, and the owner's input bounds.
* A blind second implementation of all 20 tasks (written only from the statements and the owner's answers) passes the grader.
* Not testable here: the sandbox has Python 3.10 and no numpy; the grader code avoids 3.11+ features and treats numpy scalars/arrays
  as described above, which I tested with numpy-like stand-in classes.
