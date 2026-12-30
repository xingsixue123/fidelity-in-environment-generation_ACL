# Grader decisions (batch_0)

## Files

| file | role |
|---|---|
| `verifier.py` | `verify(task_id, code) -> "PASS" / "FAIL"` (and a debug helper `explain(task_id, code)` that also returns the reason) |
| `_runner.py` | child-process harness (run with `sys.executable`; never imported by the grader) |
| `tests.json` | per task: function name, test inputs, expected outputs (tagged JSON so that tuples, lists and big ints are preserved) |
| `tools/gen_tests.py` | deterministic generator of `tests.json` (reference implementations `REF_*`, input generators `GEN_*`) |
| `tools/run_examples.py`, `tools/explain_examples.py` | replay the 60 graded example submissions (all 60 verdicts reproduced) |
| `tools/variants.py` | 89 hand-written correct, buggy and hostile submissions with the intended verdict (all 89 as intended) |

## How a submission is run

* The code is written to a fresh temp directory and run with `sys.executable _runner.py` in a **separate process**
  (new session, cwd = temp dir, stdin/stdout/stderr = pipes or devnull, `RLIMIT_AS` = 4 GiB, BLAS threads = 1).
  The grader directory is removed from the child's `sys.path`.
* The program is executed as a module named `submission` (so `if __name__ == "__main__":` blocks do **not** run).
  Any exception while loading (`SyntaxError`, a stray `python` line raising `NameError`, `SystemExit`, `input()`
  hitting EOF, ...) or a missing function means **FAIL**. This matches the reference's "program could not be loaded"
  verdicts.
* The child receives only the test **inputs** on stdin. Each call gets a fresh copy of the arguments, so
  submissions that mutate their input are not penalised. The child stops at the first exception and writes plain
  type-tagged data (`None/bool/int/float/str/list/tuple/dict/set`; numpy scalars are mapped to the Python scalar).
  Anything else becomes an opaque value that equals nothing. **All comparisons happen in the parent**, so an object
  with an always-true `__eq__` cannot fool the grader.
* Time limit: **12 s wall clock for the whole test suite** of a task. Every reasonable solution, including the
  naive O(n) and O(n²) ones I tried, needs < 0.1 s. Timeout, crash, `os._exit` or missing results mean FAIL. The
  process group is killed on exit or timeout. A `verify` call therefore takes about 0.05 s normally and ≤ ~13 s
  worst case. `verify` never raises: any internal error gives "FAIL".
* PASS only if **every** test call returns the expected value.

## Output comparison (all tasks)

This follows EvalPlus/HumanEval+ conventions, which the reference grader evidently uses (its failing calls are the
original HumanEval tests followed by EvalPlus-style mutated inputs):

* First `out == expected` with Python semantics. A tuple never equals a list, so `bf` must return a tuple, `get_row`
  a list of tuples and `pluck` a list. `1 == True` and `6.0 == 6` are accepted.
* If the expected value is a float or a list/tuple of floats and `==` fails: same container type and length are
  required, and each element must satisfy `|out - exp| <= 1e-6 + 1e-7*|exp|` (EvalPlus default atol 1e-6, rtol 1e-7).
  This rejects rounding to 2 decimals (`18.38` vs `18.375`, as in the reference examples) but accepts different
  floating-point formulae.

## Expected values: spec-correct, matching the reference's corrections

The graded examples show that the reference grader's expected values follow the **statement**, not the original
HumanEval reference solution, wherever that solution is wrong: `multiply(-6,-9)=54`, `add_elements` counts `-89` as
two digits, `x_or_y(-2,0,1)=1`, `modp(0,1)=0`, `change_base(0,3)='0'`. I use spec-correct reference implementations
everywhere. The one place where the reference keeps a literal reading is `is_bored('I') == 0`, which I reproduce
(see P091). Every task's suite starts with the original HumanEval test calls plus the inputs quoted in the examples,
followed by random inputs from a fixed seed. I avoided inputs on which the statement is genuinely ambiguous and the
examples give no hint.

## Per task

**P001 `separate_paren_groups`.** Inputs: strings of `(`, `)` and spaces only, made of balanced top-level groups,
with 0–6 spaces between groups, spaces inside groups, leading or trailing spaces, adjacent groups without
separators (`'()()()'` gives three groups), `''` and `'   '` (both give `[]`), and one long input of 300 groups.
Expected: the top-level groups in order, with spaces removed. 218 tests.

**P003 `below_zero`.** Inputs: integer lists of length 0–3001, including random walks that touch exactly 0 (not
below zero, so False) and huge ints. Expected: True iff some prefix sum is < 0. `[]` gives False. 269 tests.

**P021 `rescale_to_unit`.** Inputs: float lists of length 2–30 with `max > min` (an all-equal list is excluded: the
statement leaves it undefined). Magnitudes are 0.01–1000 or 1e5 with a non-negligible range, to avoid catastrophic
cancellation. Expected: `(x-min)/(max-min)`, compared with the float tolerance. The result must be a list
(a numpy-array `.tolist()` is fine). 214 tests.

**P044 `change_base`.** Inputs: `x >= 0` (up to 2**64 and 3**40), `base` in 2..9 ("less than 10"). Includes `x = 0`
for every base, `x = 1`, `x = base`, `x = base-1` and `x = base**2`. Expected: digit string, with `x = 0` giving
`'0'` (reference example). The result must be a `str`. 196 tests.

**P045 `triangle_area`.** Inputs: non-negative ints and floats (≤ ~1e9), including `(10.5, 3.5)` and zero sides.
Expected: `a*h/2` as a float, compared with the float tolerance. Integer floor division and rounding fail. 163
tests.

**P049 `modp`.** Inputs: `n >= 0` (up to 50 000), `p >= 1` (up to 2**64+1), including `(0,1)` giving 0 and
`(19,2)` giving 0 (reference examples) and the original `(1101,101)`. Expected: `pow(2,n,p)`. n stays moderate, so
an O(n) loop easily passes, but `math.pow` (overflow) and recursion of depth n fail on the original tests. 169
tests.

**P051 `remove_vowels`.** Inputs: ASCII strings (letters, digits, punctuation, spaces, tabs, newlines), up to 5000
chars. Vowels are `aeiouAEIOU`. `y`/`Y` is kept (reference example `'ybcd'`). Everything else, including
whitespace, is preserved. 217 tests.

**P068 `pluck`.** Inputs: lists of non-negative ints (length 0–1001, values up to 1e9), including `[]`,
all-odd lists, ties and the reference input `[10000,1,1,7,1,1]`. Expected: `[min_even, first_index]` or `[]`.
The result must be a list. 214 tests.

**P079 `decimal_to_binary`.** Inputs: ints `>= 0` up to 10**30 (negatives are not meaningful). Expected:
`'db' + bin(n)[2:] + 'db'`, with 0 giving `'db0db'`. 119 tests.

**P087 `get_row`.** Inputs: ragged lists of int lists (including empty rows, the empty outer list and negative
values). x may be absent. Expected: list of `(row, col)` **tuples**, rows ascending, columns descending within a
row. 186 tests.

**P091 `is_bored`.** Expected value: the HumanEval definition, `re.split(r'[.?!]\s*', S)` and count the sentences
whose first two characters are `"I "`. Accordingly `is_bored('I') == 0` (reference example) and a sentence that is
only `I` counts 0. Inputs: the original tests, the quoted example, and generated texts of sentences joined by
`.`, `?` or `!`, followed by one space, two spaces or **no** space (the statement makes these the delimiters,
whatever follows). Some sentences start with `I ` and others with `It/Is/In/If/Ivy/bIt/...`. `I` also appears
mid-sentence, with and without a final delimiter. Deliberately **not** tested, because a correct-looking
`strip().startswith("I ")` solution (which the reference passes) and the HumanEval definition disagree on them:
leading whitespace at the start of the whole string, `"I "` immediately followed by a delimiter, and lowercase
`i`. 270 tests.

**P097 `multiply`.** Inputs: ints (positive, negative, zero, up to 1e20). Expected:
`(abs(a)%10) * (abs(b)%10)`, the unit digit of the absolute value (reference example `multiply(-6,-9)=54`). The
original `abs(a%10)` solution fails. 215 tests.

**P108 `count_nums`.** Inputs: int lists (length 0–20, |v| ≤ 1e6 plus 1e18), with many negative edge values
(-10, -11, -19, -91, -100, -101, ...). Expected: count of elements whose signed digit sum (first digit carries
the sign) is > 0. 220 tests.

**P117 `select_words`.** Inputs: strings of ASCII letters and spaces only (as the statement allows), including
**multiple, leading and trailing spaces**, the empty string and `n = 0` (reference example: words come from
`s.split()`, so no empty words). Consonant = any letter not in `aeiou`, case-insensitive (`y` is a consonant).
The result is a list of words in order. 243 tests.

**P122 `add_elements`.** Inputs: `1 <= len(arr) <= 100`, `1 <= k <= len(arr)`, ints in roughly ±1e4 including
negatives. "At most two digits" means `abs(e) < 100`, so negative two-digit numbers count (reference examples
`-287` and `-385`). The original `len(str(e)) <= 2` fails. 212 tests.

**P129 `minPath`.** Inputs: N×N grids, N = 2..10, holding a permutation of 1..N², with k = 1..20. Also all
original HumanEval tests, including `[[1,3],[3,2]], 10` (not a permutation, but part of the original suite and
the answer is still unique). Expected: `[1, m, 1, m, ...]` where m is the smallest neighbour of 1. Sizes keep
pruned or greedy searches fast, while unpruned enumeration of all paths times out on the original k=12 test. 163
tests.

**P140 `fix_spaces`.** Expected: every maximal run of ≥ 3 spaces becomes `-`; every other space becomes `_`
(`re.sub(' {3,}','-',t).replace(' ','_')`). This includes runs of 1–2 trailing spaces (`'ab  '` gives `'ab__'`).
The original HumanEval solution maps those to a single `_`. That is a spec violation, and by the same logic the
reference uses for P044, P049, P097, P122 and P150, it is not honoured. Inputs: words of letters, digits and
punctuation with space runs of 1–6, leading and trailing runs, `''`, and strings of only spaces. Only `' '` counts
as a space. 273 tests.

**P142 `sum_squares`.** Inputs: int lists, length 0–40, |v| ≤ 1e4. Expected: square at indices ≡ 0 mod 3, cube
at indices ≡ 0 mod 4 that are not multiples of 3, otherwise unchanged, then summed. 208 tests.

**P148 `bf`.** Inputs: all 64 ordered pairs of the eight planets, plus invalid names (`Pluto`, `Sun`, `Moon`,
`Makemake`, `''`, `Ceres`, `Eris`, ...) in either position or both. Case or whitespace variants of valid names are
deliberately not used (ambiguous). Expected: a **tuple** of the planets strictly between the two, ordered by
distance from the Sun, regardless of argument order. Same planet or any invalid name gives `()`. A list result
fails. 98 tests.

**P150 `x_or_y`.** Inputs: n from -20 to 1e5 (negatives, 0, 1, 2, squares of primes such as 4, 9, 25, ...,
1369, and large primes like 99991 and 65537). x and y are distinct ints. Expected: x iff n is prime (n ≥ 2 with no
divisor), otherwise y. Negative n gives y (reference example `x_or_y(-2,0,1)=1`). 239 tests.

## Validation performed

* All 60 graded example submissions are reproduced (30 FAIL / 30 PASS). Each FAIL is caught by the same kind of
  input as the reference reports (e.g. `'I'`, `(-6,-9)`, `[10000,1,1,7,1,1]`, `(0,1)`, load-time `NameError`).
* 89 hand-written programs (`tools/variants.py`) give the intended verdict. They cover alternative correct
  implementations (which must PASS), typical bugs, the original HumanEval solutions where they deviate from the
  spec (which must FAIL), and hostile programs: infinite loops at import and at call, `sys.exit`, `os._exit`,
  `input()`, a memory bomb, always-equal objects, spawned subprocesses, monkeypatched builtins, input mutation and
  heavy printing.
* Concurrent `verify` calls (16 threads) give identical results.
