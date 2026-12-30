# Grader decisions

Files:

| file | role |
|---|---|
| `verifier.py` | `verify(task_id, code) -> "PASS" \| "FAIL"` (also `verify_with_reason` for debugging, and a CLI: `python verifier.py P097 sub.py`) |
| `tests_data.json` | the fixed hidden test set: per task the function name, comparison mode, and the tests (argument tuple and expected value, both stored as Python literal reprs) |
| `dev/gen_tests.py` | regenerates `tests_data.json` from a fixed seed; holds the reference implementations and checks every generated input against the domain listed below |
| `dev/selftest.py` | 126 correct and deliberately wrong submissions with their expected verdicts, plus API checks (all pass) |

The task owner's answers are followed as given. Where they are silent, the choice made is marked **(own call)**.

## Global decisions

### How a submission is run
- Each `verify` call starts **one fresh subprocess** (`sys.executable -c <harness>`). It runs in its own session/process group, with a private temp dir as cwd and stdin/stdout/stderr all set to `/dev/null`. Nothing is ever `exec`'d in the grader's process.
- **The source runs exactly as submitted.** Nothing is prepended (no `from typing import List`), and Markdown fences or prose are not extracted, so they give a SyntaxError and FAIL. The one exception: a single leading UTF-8 BOM is dropped, because the interpreter also accepts it when running a file. `bytes` input is decoded as UTF-8.
- The code is compiled and executed as a module named `solution`, so all top-level code runs. Any exception or crash there FAILs, including `input()`, which hits EOF. `sys.exit()` / `sys.exit(0)` at top level counts as a normal end of the program, and the definitions made so far are used. A non-zero exit FAILs.
- **`if __name__ == '__main__':` blocks are not run** **(own call)**. The function is what is graded. A demo block can read stdin or assert the statement's own inconsistent examples (e.g. `bf("Earth","Mercury") == ("Venus")`), and neither should fail a correct function. This matches how function-level benchmarks import solutions.
- After loading, the module must have a callable attribute with the task's function name. It is called with **positional** arguments, so parameter names don't matter.
- **All tests of a call run in the same process, in a fixed order** **(own call)**. A function must keep working across repeated calls, so state that leaks between calls and gives wrong answers FAILs. Each call gets freshly built argument objects, so **mutating the arguments is tolerated** (owner); only the return value is compared, and it is captured immediately after the call.
- `PYTHONHASHSEED=0` in the child, so set/dict iteration order of strings is the same on every run and verdicts are reproducible **(own call)**. `breakpoint()` is disabled, and BLAS/OpenMP thread pools are limited to 1 thread. Other `PYTHON*` variables of the caller are dropped, except `PYTHONHOME` and `PYTHONPATH`. The grader's own directory is removed from `PYTHONPATH`, and `''` (the cwd) is removed from `sys.path`.

### Limits
- **4 s wall time per input** (owner: max(4 s, 4 × reference); the reference takes milliseconds). The child measures each call. The parent also enforces 4 s + 1 s slack since the previous result, which covers hangs, sleeps and lost output.
- **10 s** for interpreter start-up plus the submission's top-level code **(own call)**.
- **25 s hard cap per `verify` call** (README: at most about 30 s) **(own call)**. The suites are sized so that reasonable correct solutions finish far below this. The slowest acceptable style, an O(n) loop for P049, takes about 0.9 s for the whole suite here.
- Resource limits **(own call)**: `RLIMIT_AS` 4 GiB (generous so that `import numpy` always works), `RLIMIT_CPU` 60 s, `RLIMIT_FSIZE` 64 MiB, no core dumps. After every call the whole process group is SIGKILLed (stray threads and forked children included) and the temp dir is removed.
- Evaluation is fail-fast: the first wrong answer, exception, crash or time-out ends the call with FAIL.

### Comparing outputs
- The child turns each return value into a canonical, type-tagged form (None / bool / int / float / str / list / tuple / dict). The parent rebuilds plain builtin objects from it and compares them with the expected value. **Expected values never enter the child process.**
- **Exact tasks use Python `==`** (owner): `1`/`0` for `True`/`False` passes, and `6.0` passes where it is exactly equal to `6`. A list never equals a tuple, so P087 `[row, col]` lists FAIL and a P148 list FAILs. Subclasses of builtins are reduced to their builtin value, so a custom `__eq__` cannot fake a match. numpy scalars (`np.int64`, `np.float64`, `np.bool_`, 0-d arrays) are converted with `.item()`, which gives the same result `==` would. `Fraction`/`Decimal` become int when integral and float otherwise. Any other object (numpy arrays, sets, generators, custom classes, ...) never compares equal, so returning a numpy array for P021 FAILs (owner).
- **P021 / P045 use absolute tolerance 1e-6** (owner). P021 needs a `list` of the same length whose numeric elements are each within 1e-6. P045 needs a single int/float within 1e-6. NaN never matches. P021 does not need exactly 0.0 and 1.0.

### Test set
- **The test set is fixed** (owner): `tests_data.json` has 3,660 tests, and every call uses exactly those. They are produced by `dev/gen_tests.py` with seed `20261207`.
- They combine the statement's examples, the edge cases the owner named, hand-picked boundaries, and seeded random inputs. All of them are inside the domain the owner described: lists of at most 70 elements, get_row grids of at most 8×14, strings of at most 650 characters, parenthesis nesting up to depth 18, and the stated integer magnitudes.
- Expected values come from straightforward references that follow the **literal statement** as clarified by the owner. P021 and P045 references are computed in exact rational arithmetic and then rounded to float. The P129 reference is an exact lexicographic search and is checked against the greedy solution.

### Protection against tampering (best-effort, own call)
There is no OS sandbox, because none is available without privileges. The protections are:
- a separate process, process group and temp dir;
- resource limits;
- results travel over a private pipe, so printing "PASS" does nothing;
- the harness keeps its own references to the functions it needs;
- expected outputs are kept out of the child;
- the grader directory is not importable from the child.

A deliberately malicious program running as the same user could still read files or signal other processes. That is outside the threat model of model-written solutions.

## Per-task decisions

| task | function | tests | valid inputs (what is tested) | comparison / notable expectations |
|---|---|---|---|---|
| P001 | `separate_paren_groups` | 184 | Strings made only of `(`, `)` and U+0020. With spaces removed they are a concatenation of balanced groups, with nesting depth ≤ 18 and length ≤ 650. Spaces can appear anywhere: inside groups, between groups, leading/trailing, repeated. Groups may also touch with no space (`'()(())'`). `''` is tested and must give `[]`; a spaces-only string is not tested (owner). | `==`; the top-level groups in order with spaces removed. |
| P003 | `below_zero` | 195 | Lists of 0–70 ints with \|v\| ≤ 1e9, including `[]`. Includes walks that touch exactly 0 without going below (False), one-unit dips that recover (True), and lists that go negative only at the end. | `==` (so 1/0 pass). |
| P021 | `rescale_to_unit` | 183 | Lists of 2–70 floats in [-1000, 1000] with max − min ≥ 0.01. Lists where every value is equal are not valid (the transform does not exist). Includes repeated min/max values and negative values. | `list`, same length, each element within 1e-6 (owner). Tuples and numpy arrays FAIL. |
| P044 | `change_base` | 312 | 0 ≤ x ≤ 10^6, base 2–9 (owner: no negative x, base < 10). Covers `change_base(0, b)` for every b, x < base, x = base, base^k − 1 / base^k / base^k + 1 for all k (catches float-`log` digit counting), and `x` in base `x+1`. | `==`; `change_base(0, b) == '0'`, so `''` FAILs (owner). Returning an int FAILs. |
| P045 | `triangle_area` | 120 | Positive ints 1–1000 and positive floats 0.1–1000 with 1–3 decimals, in all mixes. | Single number within 1e-6 of a·h/2 (owner). `a*h//2` FAILs on odd products. |
| P049 | `modp` | 119 | 0 ≤ n ≤ 1.05e6, 1 ≤ p ≤ 1.05e6. p is often composite or even (including p = 2), and p = 1 is tested (owner). 18 tests have n ≥ 5·10^5. | `==`; `modp(n, 1) == 0` for every n, including `modp(0, 1) == 0`, so the classic `ret = 1` loop FAILs. O(n) loops and `2**n % p` pass well within the limits; `math.pow` overflows and FAILs. |
| P051 | `remove_vowels` | 157 | ASCII printable characters plus `\t`, `\n`, `\r` (no `\x0b`/`\x0c`, no non-ASCII), length ≤ 650. Includes `''`, all-vowel strings, and `y`/`Y` (owner: kept). | `==`; only `aeiouAEIOU` are removed. Everything else, including whitespace, is kept. |
| P068 | `pluck` | 175 | Lists of 0–70 non-negative ints up to 10^4, including `[]` (statement example 3), all-odd lists and many duplicates. | `==` with `[value, index]` (a list) or `[]`. The smallest even value wins, and ties go to the smallest index. A tuple FAILs. |
| P079 | `decimal_to_binary` | 140 | 0 ≤ n ≲ 1e31 (largest is 2^103 + 1), including 0 and 2^k − 1 / 2^k / 2^k + 1 around float-precision boundaries. | `==`; `decimal_to_binary(0) == 'db0db'` (owner). |
| P087 | `get_row` | 167 | Ragged lists of 0–8 rows with 0–14 int columns each, including `[]`, `[[]]` and empty rows. x usually occurs; sometimes it is absent. | `==` with a list of **tuples** sorted by row ascending, then column descending. `[row, col]` lists FAIL (owner). |
| P091 | `is_bored` | 210 | Plain ASCII sentences (letters, spaces, `.?!`) of length ≤ 650. Includes leading spaces at the start of the string, sentences with no space after the delimiter (`'Hi.I am'`), repeated delimiters (`'...'`, `'?!'`), lowercase `'i '`, words that start with I (`It`, `In`, `Is`, ...), and lone `'I'` sentences. Not tested (owner): sentences starting with `I,` or `I'm`. Also not generated **(own call)**: a lone `I` followed by whitespace before the delimiter, an edge the owner did not settle. | `==`. Split on `.`, `?`, `!`. A sentence counts iff, after stripping surrounding whitespace, it starts with `'I '` (capital I followed by a space) (owner). So `is_bored('I') == 0`, `' I am here'` gives 1, `'Hi.I am here'` gives 1, and lowercase `'i '` does not count. The original `re.split(r'[.?!]\s*')` + `[0:2]=='I '` reference FAILs on the leading-space case. |
| P097 | `multiply` | 225 | Ints with \|a\|, \|b\| ≤ 1e10. Negatives are tested heavily: 159 tests have a negative operand whose last digit is not 0 or 5. | `==`; product of the decimal last digits, ignoring the sign: `multiply(-13, 4) == 12` (owner). Python's `-13 % 10 == 7` FAILs. |
| P108 | `count_nums` | 186 | Lists of 0–70 ints, mixing small values, values up to 1e4, and huge values up to about 1e85 of both signs. | `==`; the first digit of a negative number counts as negative (`-11` gives 0, `-12` gives 1). |
| P117 | `select_words` | 199 | Strings of ASCII letters and U+0020 (≤ 650 chars), including `''`. n ≥ 0, and n = 0 is tested (62×). A few strings have leading, trailing or repeated spaces. Those are allowed by "only letters and spaces"; 7 of them use n = 0 **(own call)**. | `==`. Words are maximal runs of letters, in order; `''` is never a word. Consonant = any letter outside `aeiouAEIOU`, so `y` is a consonant (owner). n = 0 returns the words with no consonants. |
| P122 | `add_elements` | 201 | 1–70 ints with 1 ≤ k ≤ len. Mixes -99..-10 (147 tests have one in the first k), ±(0..99), the ±10/±99/±100/±101/±999 boundaries, and larger values. | `==`; sum of `x` in `arr[:k]` with \|x\| ≤ 99. The sign is not a digit (owner), so `len(str(x)) <= 2` FAILs. |
| P129 | `minPath` | 148 | N×N permutation grids with N = 2–5 and 1 ≤ k ≤ 25 (owner). 22 tests have k = 25. | `==` with a list. The answer is `[1, m, 1, m, ...]`, where m is the smallest neighbour of 1. Exhaustive 4^k search times out and FAILs (owner). A tuple FAILs. |
| P140 | `fix_spaces` | 195 | Strings ≤ 650 chars with ASCII words, tabs, newlines, `\r\n` and Chinese characters (owner). Space runs have length 1–6 and appear at the start, middle and end. | `==`. Only U+0020 is a space. A run of 1–2 spaces becomes the same number of `_`, a run of ≥ 3 becomes a single `-`, and every other character is unchanged. **(Own call, literal statement):** a trailing run of exactly two spaces becomes `'__'` (11 tests). The original HumanEval reference outputs a single `'_'` there and FAILs. |
| P142 | `sum_squares` | 172 | Lists of 0–70 ints with \|v\| ≤ 3e9 (owner). | `==` against the exact integer. Float arithmetic (`math.pow`, `float(...)`) is exact on small cases, but loses precision on the large-value tests and FAILs there (owner). The index rule: i % 3 == 0 → square; otherwise i % 4 == 0 → cube; otherwise unchanged. |
| P148 | `bf` | 106 | All 64 ordered pairs of correctly spelled planet names, plus invalid names: `Pluto`, `''`, `Sun`, `Moon`, `Ceres`, misspellings like `Jupyter`/`Earht`/`Marss`, ... Lowercase or space-padded real names are not tested (owner). | `==` with a **tuple** of the planets strictly between the two, sorted by distance from the Sun (either argument order). Same planet twice, or any invalid name, gives `()`. A list FAILs (owner). |
| P150 | `x_or_y` | 266 | -101 ≤ n ≤ 7921 (owner), with distinct int x, y. 56 tests have n ≤ 0. Includes 0, 1, 2, negatives of primes, squares of primes (up to 7921 = 89²), Carmichael numbers, and primes near 7919. | `==`. Returns x iff n is prime. Every n ≤ 1 (including all negatives) returns y (owner), so the original reference, which returns x for n ≤ 0, FAILs. O(n) trial division is fine. |
