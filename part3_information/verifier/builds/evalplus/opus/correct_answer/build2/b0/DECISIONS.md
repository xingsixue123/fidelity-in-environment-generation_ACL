# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"` (and `verify_verbose`, which also returns a
one-line reason; handy for debugging: `python verifier.py P003 some_file.py`).

## How a submission is judged (all tasks)

* **Tests.** For every task the grader builds a fixed list of test inputs. The list combines the docstring
  examples, the edge cases listed below, and a few hundred random inputs from a fixed-seed generator, so the
  tests are the same on every call. A trusted reference implementation inside `verifier.py` computes the
  expected outputs in the grader process. Submissions never see the expected outputs.
* **Isolation.** The submission is written to a fresh temporary directory and runs in a separate
  `sys.executable` subprocess. That subprocess has its own session/process group, stdin/stdout/stderr
  connected to `/dev/null`, `RLIMIT_AS` = 4 GiB, a CPU-time limit, a file-size limit and `PYTHONHASHSEED=0`
  (so set-order-dependent code behaves deterministically). The program is executed as a module named
  `__submission__`, so `if __name__ == "__main__":` blocks do **not** run, and printing is harmless. The
  function is looked up by its name from the statement (`minPath`, `bf`, `x_or_y`, …).
* **Calls.** Each test gets a fresh copy of its arguments, so a submission that mutates its input does not
  affect later tests. Any exception during a call, including `SystemExit`, counts as a failure.
* **Results.** Return values travel back as type-tagged JSON: int/float/bool/str/None/list/tuple; numpy
  scalars are mapped to int/float/bool, and anything else becomes "other", which never compares equal.
  Nothing is unpickled or executed in the grader process.
* **Verdict.** FAIL on any of: syntax error, exception while loading the program, missing function, exception
  on any test, timeout, crash/killed process, or any output that does not match. Otherwise PASS.
* **Time limit.** 10 s wall clock for the whole batch of a task's tests, run in a single subprocess. Every
  reference solution finishes the batch in under 0.1 s, so the limit only catches hangs and hopeless
  slowness (e.g. exponential search in P129). On timeout the whole process group is killed, so the worst
  case for one `verify` call is about 10 s.
* **The program must stand alone.** Nothing is pre-imported. For example, a P001 submission that uses
  `List[str]` without `from typing import List` crashes on load and therefore FAILs. Markdown fences around
  the code are a syntax error and FAIL.
* **Result types.**
  - Where the statement names a container type, that type is required: list for P001, P021, P068, P117 and
    P129; tuple for P148; list *of tuples* for P087.
  - Integer-valued answers must be an int, or a float equal to the exact value. `bool` is never accepted as
    a number.
  - Boolean answers (P003) must be `bool`.
  - Strings must match exactly.
* **Policy on ambiguity.** If the statement is silent or ambiguous about an input, that input is **not
  tested**, so every reasonable reading passes. If the statement is clear, the edge case **is** tested, even
  where the well-known original "canonical" solution to that problem gets it wrong. This applies to P044
  x=0, P097 negative inputs, P122 negative two-digit numbers, P140 trailing double spaces and P150 n=0. In
  each of these cases the provided reference answer follows the statement.

## Per-task decisions

| Task | Valid inputs used | Expected output / comparison | Notes, edge cases, ambiguities |
|---|---|---|---|
| P001 `separate_paren_groups` | Strings of `(`, `)` and spaces only. With spaces removed, the string is a concatenation of balanced top-level groups. Spaces can appear anywhere, including inside groups; groups may be adjacent with no space (`"()()"`). Includes `""` and all-space strings (→ `[]`), depth up to ~8, and a few long inputs of ~40 groups. | Exact `list` of `str`, in order, with spaces removed. | Adjacent groups are separate groups: spaces are ignored, so groups are defined by balance. This catches "split on spaces" solutions. |
| P003 `below_zero` | Lists of ints, including `[]` (→ False), lists whose balance returns to exactly 0 (→ False), large values, and lists of length 1500. | Must be a `bool` with the right value. | `<= 0` is wrong (touching zero is not *below* zero). |
| P021 `rescale_to_unit` | Lists of floats, length ≥ 2, **not all equal** (max − min ≥ 0.1), values in [−1000, 1000]. Inputs are well conditioned. | A `list` of the same length; every element an int/float within **1e-6 absolute** of `(x−min)/(max−min)`. | All-equal lists are excluded: no linear map sends min→0 and max→1 there, so the statement cannot be satisfied (the reference returns zeros, others might divide by zero). Lists shorter than 2 are excluded by the statement. Returning a numpy array fails because a list is required. |
| P044 `change_base` | Integers `x ≥ 0` (up to 10^18), `2 ≤ base ≤ 9`. Includes `x = 0`, values below the base, and powers of the base ±1. | Exact `str`, no leading zeros; **`change_base(0, b) == "0"`**. | Negative `x` is not tested (how to write the sign is not specified). Base ≥ 10 is excluded by the statement and base 1 is meaningless. Returning `""` for 0 is not a representation of 0, so it FAILs. |
| P045 `triangle_area` | Positive side and height: ints 1..1000 and floats (0.1..500, up to 4 decimals). | Any int/float within `math.isclose(rel_tol=1e-9, abs_tol=1e-9)` of `a*h/2`. | `a*h//2`, or rounding the result, FAILs (e.g. 5,3 → 7.5). |
| P049 `modp` | `0 ≤ n ≤ 100000` (many in 54..5000 to expose float overflow and precision loss), `p ≥ 2`, up to ~10^30, including 2^64 and 2^64+1. | Integer equal to `pow(2, n, p)`. | `p = 1` is not tested: it is a degenerate modulus, and the classic loop solution returns 1 for `n = 0`. `n` is capped at 1e5 so that O(n) loops and plain `2**n % p` pass easily; float/`math.pow`/fixed-width numpy approaches fail, which is what "be aware of numerics" means. |
| P051 `remove_vowels` | ASCII text with letters, digits, punctuation, spaces, tabs and newlines; includes `""`. **No `y`/`Y` in any input.** | Exact `str`. Vowels are `aeiouAEIOU`; everything else, newlines included, is kept. | Whether `y` is a vowel is ambiguous, so it is never tested. |
| P068 `pluck` | Lists of non-negative ints, length 0..30 plus four lists of length 10000; values up to 10^12; includes all-odd lists, zeros and repeated minima. | Exact `list`: `[]` or `[value, index]`. | `[]` is tested even though the constraints say length ≥ 1, because the docstring's own example uses it. Ties go to the smallest index. 0 is even, which catches `if not m` bugs. A tuple result FAILs ("returned in a list"). |
| P079 `decimal_to_binary` | Integers `0 ≤ d ≤ 10^20`, including 0. | Exact `str`: `"db" + bin(d)[2:] + "db"`, so `0 → "db0db"`. | Negative inputs are not tested (unspecified). |
| P087 `get_row` | Ragged lists of int rows: 0–8 rows, rows of length 0–9, small value ranges so matches are frequent. `x` may be absent. | Exact `list` of `(row, col)` **tuples**, sorted by row ascending, then column descending. | A list of lists FAILs (the statement says list of tuples). |
| P091 `is_bored` | Sentences of ASCII words joined by `.`, `?`, `!` (sometimes doubled), followed by 0–3 spaces; the last delimiter is optional. Includes `""`, the word "I" mid-sentence, words that start with I (`Is`, `It`, `If`, `Ice`, `Iowa`, `IT`, `Iam`…), and no space after a delimiter (`"Hello.I am Bob"`). | Integer count. | A sentence counts if its first word is exactly `I`. Inputs are chosen so that four plausible readings agree on every test: canonical `re.split(r'[.?!]\s*')` + `s[0:2]=='I '`, `strip().startswith('I ')`, first-word `== 'I'`, and `^\s*I\b`. Any test where they disagree is dropped. Never generated: a sentence that is just `I` (`"I!"`), `I` followed by a comma or apostrophe, lowercase `i`, leading whitespace at the start of the text, and tabs or newlines. |
| P097 `multiply` | Ints in ±100, ±10^6 and ±10^15, **including negatives with every last digit** and 0. | Integer `(|a| mod 10) · (|b| mod 10)`; an exactly equal float is accepted. | The unit digit of −14 is 4. So `abs(a % 10)` (gives 6) and `a % 10` FAIL; the docstring's `(14, -15)` example happens to pass with them. Printing is allowed. |
| P108 `count_nums` | Lists of ints (length 0–25, magnitudes up to 10^12), many negatives, including −10, −100, −91, −910. | Integer count of elements whose signed digit sum is > 0. | Signed digit sum: −123 → −1+2+3 = 4. 0 has sum 0 and is not counted. |
| P117 `select_words` | Letters and spaces only, including `""`. Mostly single spaces between words, but some inputs have runs of spaces and leading/trailing spaces (the statement allows "letters and spaces"). **`n ≥ 1`**. | Exact `list` of `str`, in original order. | Consonant = a letter other than a/e/i/o/u, case-insensitive; **`y` is a consonant** ("Mary" has 3 consonants in the docstring). `n = 0` is not tested because "natural number" is ambiguous about 0, so `split(' ')` solutions are not penalised for empty tokens. |
| P122 `add_elements` | `1 ≤ len(arr) ≤ 100`, `1 ≤ k ≤ len(arr)`. Ints mixing one-digit, two-digit, three-digit and large magnitudes, **negative values included**. | Integer sum of the elements of `arr[:k]` with `-99 ≤ x ≤ 99`. | "At most two digits" counts digits, not the minus sign, so −10…−99 are included. That means `len(str(x)) <= 2` FAILs. 0 has one digit. |
| P129 `minPath` | N×N grids, N = 2..12, holding a permutation of 1..N²; `k` from 1 to 30. | Exact `list` of ints. | Because the values are distinct, the unique answer alternates 1 and the smallest neighbour of 1 (checked against brute force on random small grids while building the grader). Neighbours share an edge (not diagonals). Exponential path enumeration times out at k up to 30 and FAILs. |
| P140 `fix_spaces` | Letters, digits and `.,!?` with runs of 1–6 spaces, including leading and **trailing** runs. Includes `""` and all-space strings. | Exact `str`. Each run of 1–2 spaces becomes the same number of `_`; each run of ≥ 3 becomes a single `-`. | The docstring examples fix the per-run reading and the single dash. A trailing run of exactly two spaces must become `"__"`, so the canonical solution, which emits one `_` there, FAILs. |
| P142 `sum_squares` | Lists of ints, length 0–40, magnitudes up to 10^4, negatives included. | Integer. Index % 3 == 0 → square; else index % 4 == 0 → cube; otherwise unchanged; then sum. | Index 0 is a multiple of 3, so it is squared. Squaring takes priority over cubing (index 12). |
| P148 `bf` | All 64 ordered pairs of the eight exact names, including the same planet twice and both orders; invalid names `Pluto`, `Sun`, `Moon`, `""`, `Ceres`, `Earthh`, `"Mercury Venus"`, … | Exact **`tuple`** of `str`, ordered by distance from the Sun. `()` for invalid names, equal or adjacent planets. | The docstring's `("Venus")` is read as the 1-tuple `("Venus",)`. Wrong capitalisation (`"earth"`) and padded names are not tested (case-sensitivity is ambiguous). A list result FAILs. |
| P150 `x_or_y` | `0 ≤ n ≤ 10^6`: all n in 0..119, random values, squares of primes, products of consecutive primes, Carmichael 561. `x ≠ y`, mostly ints, some strings and floats. | Exactly `x` if n is prime, otherwise `y` (type and value must match). | **0 and 1 are not prime**, so the canonical solution, which returns `x` for `n = 0`, FAILs. Negative `n` is not tested: whether −7 counts as prime depends on convention. |

## Testing done

* All 20 provided reference answers PASS, each in under 0.1 s.
* `selftest/cases.py` holds 106 hand-written submissions: alternative correct solutions, the
  original canonical solutions, typical wrong answers and hostile programs (infinite loops at import and
  in the call, `sys.exit`/`os._exit`, `input()` at import, a memory bomb, a forked child process that spins forever, heavy
  printing, input mutation, missing function, syntax error, markdown fences, wrong result types).
  `python selftest/run_selftest.py <ref_dir>` reports 0 mismatches. Cases that need numpy are skipped
  where numpy is not installed.
* Brute-force cross-check of the P129 reference on 200 random small grids. Concurrent `verify` calls from
  16 threads are safe.
