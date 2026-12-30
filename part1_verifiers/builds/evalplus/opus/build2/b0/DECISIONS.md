# Grader decisions

Files:

| file | purpose |
|---|---|
| `verifier.py` | `verify(task_id, code) -> "PASS" \| "FAIL"` |
| `tests_data.json` | per task: entry-point name, time limit, test inputs (`repr` of the argument tuple) and expected outputs (`repr`) |
| `tools/gen_tests.py` | deterministic generator of `tests_data.json`. It holds reference implementations written from the statements, cross-checks and input-validity filters |
| `tools/selftest.py` | 103 correct and deliberately wrong submissions with their expected verdicts (all currently as expected) |

## How a submission is judged (all tasks)

1. **Isolation.** Each call writes the submission and the test inputs to a fresh temporary directory and runs a small harness there with `sys.executable`. The harness runs in its own session/process group with stdin, stdout and stderr set to `/dev/null`. Best-effort rlimits apply: 4 GiB address space, CPU time of 2×limit+5 s, 256 MiB file size, no core dumps. The submission is never `exec`'d in the grader process.
2. **Loading.** The source is executed as a module whose `__name__` is `"__submission__"`, so `if __name__ == "__main__":` blocks do **not** run. Top-level code does run: prints are discarded, and an exception at import time (syntax error, `NameError` from e.g. a missing `from typing import List`, `input()`, `sys.exit()`) means FAIL. The entry point must then exist under the task's function name and be callable.
3. **Calls.** For every test the harness re-parses the arguments from their `repr`, so each call gets fresh objects and mutating an input is harmless. It calls the function once and records the return value, or the exception (FAIL).
4. **Result transport.** Return values are converted in the subprocess to a type-tagged JSON tree:
   - Tags: `none`, `bool`, `int` (hex), `float` (repr), `str`, `list`, `tuple`, `other`.
   - Numpy scalars are converted with `.item()`.
   - Anything else (ndarray, dict, set, generator, custom objects) becomes `other` and never matches.

   The grader only `json.load`s this file; nothing from the submission is unpickled or evaluated. Objects with a custom `__eq__` therefore cannot fake a match, and `str`/`int`/`tuple` subclasses are compared by value.
5. **Comparison** (with the expected values from `tests_data.json`):
   - **Containers:** `list` must be a `list` and `tuple` a `tuple`, with the same length. The statements say which one to return, and Python's `==` distinguishes them as well. Elements are compared recursively.
   - **`str`:** exact equality.
   - **Expected `int` or `bool`:** Python numeric equality, so `1 == True` and `6.0 == 6` are accepted, matching `==` semantics. NaN and inf never match.
   - **Expected `float`** (P021, P045): the result must be finite and pass `math.isclose(got, exp, rel_tol=1e-6, abs_tol=1e-9)`. Ints are accepted, e.g. `6` for `6.0`.
6. **Verdict.**
   - PASS only if the program loads, the function exists, and every test returns a matching value, all within the task's wall-clock limit.
   - FAIL on any crash, mismatch or time-out, or if no result file is produced (e.g. `os._exit`). The whole process group is killed after the run.
   - Unknown task ids and non-string arguments give FAIL. `verify` catches everything and never raises.
7. **Time limits.** Each limit covers the whole run of one submission: interpreter start-up plus all tests of the task.
   - 10 s by default; 12 s for P049, P129 and P150, which have the largest inputs.
   - Straightforward correct solutions finish in 0.03–0.3 s; the slowest acceptable variants I tried (O(n) primality, O(n²)-ish `pluck`) take under 1 s.
   - A `verify` call therefore takes well under a second normally and at most about 12–13 s.

### Policy for choosing inputs

- Inputs come from the domain the statement allows. Expected outputs follow the statement's plain meaning, with its examples treated as binding.
- **Clear corners are tested** even where a common implementation pattern (sometimes the "obvious" reference style) gets them wrong. Examples:
  - `change_base(0, b) == "0"`
  - `modp(0, 1) == 0`
  - `x_or_y(0, x, y) == y`
  - the unit digit of `-13` is `3`
- **Genuinely ambiguous inputs are excluded** rather than guessed: cases where the statement supports more than one reasonable answer, or where the input is outside the statement's evident domain. Each exclusion is listed per task below. Conditions on the docstring's "Constraints" (e.g. list lengths) are respected.
- **Docstring examples are always included** (all of them are valid).
- Every test set mixes hand-written edge cases with seeded random cases (57–110 tests per task).
- **Cross-checks in the generator:**
  - brute-force search for P129
  - an independent run-scanner for P140
  - alternative float formulas for P021, checked to agree well inside the tolerance
  - an alternative sort for P087
  - an alternative digit sum for P108
  - an iterative modular loop for P049
  - round-trip checks for P044 and P079

## Per-task decisions

**P001 `separate_paren_groups`**
- **Inputs (81 tests):**
  - Strings of `(`, `)` and spaces whose parentheses form a balanced sequence with at least one group.
  - Spaces can appear anywhere, including inside groups and leading/trailing, in runs of 1–3.
  - Nesting depth up to 60; up to about 80 groups.
- **Expected:** a `list` of the top-level groups with all spaces removed, in order.
- **Excluded:** the empty or all-space string (the statement speaks of a string *containing* groups), unbalanced strings, and any other characters.

**P003 `below_zero`**
- **Inputs (103 tests):** lists of ints, including `[]`, zeros, big values, balances that touch exactly 0, and a dip followed by recovery.
- **Expected:** `True` iff some prefix sum is `< 0`; `[]` gives `False`.
- **Accepted:** `0`/`1` instead of `False`/`True` (numeric `==`).

**P021 `rescale_to_unit`**
- **Inputs (74 tests):**
  - Lists of 2–40 floats (Python floats only) with `max > min`.
  - Values within ±1000; range ≥ 0.05; duplicates of the min and max are included.
- **Expected:** a `list` of `(x-min)/(max-min)`, compared element-wise with the float tolerance.
- **Excluded:**
  - All-equal lists (impossible to map min→0 and max→1) and lists with fewer than 2 elements.
  - Ill-conditioned inputs (huge magnitude with a tiny range), so that mathematically equivalent formulas all pass.
- **Rejected:** a tuple or numpy array instead of a list.

**P044 `change_base`**
- **Inputs (97 tests):**
  - `x` from 0 to ~4·10^28 (up to 9^30), including `x < base`, `x == base`, and exact powers of the base and power−1 (these catch float-`log` digit counting).
  - `base` from 2 to 9.
- **Expected:** the digit string without prefix or leading zeros; `change_base(0, b) == "0"`.
- **Excluded:**
  - Negative `x`: the sign representation is unspecified.
  - `base` of 1 or ≥ 10: the statement says bases are < 10, and base 1 is degenerate.

**P045 `triangle_area`**
- **Inputs (57 tests):** positive ints (up to 12345) and positive floats (0.1–1000).
- **Expected:** `a*h/2`, compared with the float tolerance; an int result equal to it is fine.
- **FAIL:** `//` and rounding to a few decimals.
- **Excluded:** zero and negative lengths.

**P049 `modp`**
- **Inputs (90 tests):**
  - `n` from 0 to 100000, including `n > 1024` (beyond float range, per "be aware of numerics").
  - `p ≥ 1`, from 1 up to ~10^30.
- **Expected:** `pow(2, n, p)`. In particular `modp(0, 1) == 0`, since 2⁰ mod 1 = 0.
- **Accepted speed:** an O(n) loop finishes far within the limit; a recursive solution (depth > 1000 at the docstring's `n=1101`) fails.
- **Excluded:** negative `n` (2^n is not an integer) and `p ≤ 0`.

**P051 `remove_vowels`**
- **Inputs (83 tests):** ASCII text with upper/lower case letters, digits, punctuation, quotes, `\n`, `\t`, `\r`, and one 5000-character string.
- **Expected:** remove exactly `aeiouAEIOU`.
  - `y`/`Y` are **not** vowels: this is the standard 5-vowel convention, and none of the examples removes `y`.
  - Uppercase vowels are removed, per the example `'aaBAA' -> 'B'`.
- **Excluded:** non-ASCII text (whether `é` counts as a vowel is ambiguous).

**P068 `pluck`**
- **Inputs (90 tests):**
  - Lists of non-negative ints; length 0–10000. `[]` is included because the statement specifies it explicitly.
  - Includes all-odd lists, zeros, duplicate minima, and four 10000-element lists.
- **Expected:** `[min_even, first_index]` as a `list`, or `[]`.
- **Excluded:** negative values (the constraints say `0 <= node.value`).

**P079 `decimal_to_binary`**
- **Inputs (66 tests):** ints from 0 to 2^100+12345.
- **Expected:** `"db" + bin(d)[2:] + "db"`; `0` gives `"db0db"`.
- **Excluded:** negative numbers (the representation is unspecified).

**P087 `get_row`**
- **Inputs (69 tests):**
  - Ragged lists of int lists, including empty rows and an empty outer list; `x` may be absent or negative.
  - One test is 200×(0–200).
- **Expected:** a `list` of 2-`tuple`s `(row, col)`, rows ascending and columns descending within a row.
- **Rejected:** inner lists instead of tuples (the statement says "list of tuples").

**P091 `is_bored`**
- **Inputs (110 tests):**
  - Sentences built from words separated by spaces (single and double).
  - Delimiters `.`, `?`, `!`, `...`, `?!`, followed by one space, two spaces, a newline, or nothing.
  - The last sentence may lack a delimiter; the empty string is included.
  - First words include distractors starting with a capital I (`It`, `In`, `Is`, `If`, `Ice`, `Ireland`, `IBM`, `Im`, …); `I` also appears mid-sentence.
- **Expected:**
  - Split at every `.`, `?`, `!`. A sentence is a boredom iff its first whitespace-separated word is exactly `I`.
  - This includes the one-word sentence `I` (`"What? I."` gives 1) and a first sentence with leading spaces (`"  I am first. I am second"` gives 2).
- **Excluded (ambiguous):**
  - A first word like `I'm` or `I,` (`I` glued to punctuation other than a delimiter).
  - Lowercase `i` as the first word.
  - Tabs inside sentences.

**P097 `multiply`**
- **Inputs (71 tests):** ints in roughly ±10^12, including negatives (the docstring's example has one) and zeros.
- **Expected:** `(abs(a) % 10) * (abs(b) % 10)`. The unit digit of a negative number is the last digit of its magnitude, consistent with the example `multiply(14, -15) == 20`.
  - So `multiply(-13, 4) == 12`.
  - Python's `(-13) % 10 == 7` is **not** a unit digit, so solutions of the form `abs(a % 10) * abs(b % 10)` fail on negatives whose last digit is not 0 or 5.

**P108 `count_nums`**
- **Inputs (82 tests):** lists of ints (empty, negatives, zeros, up to ~10^15).
- **Expected:**
  - The signed digit sum negates only the leading digit (e.g. -123 gives -1+2+3), and the result counts the elements whose sum is > 0.
  - `0` gives 0, so it is not counted; `-11` gives 0, not counted; `-19` gives 8, counted.

**P117 `select_words`**
- **Inputs (88 tests):**
  - Strings of ASCII letters (mixed case) and spaces, including the empty string, all-space strings, and leading/trailing/multiple spaces (the statement allows "letters and spaces").
  - `n` from 1 to 8.
- **Expected:**
  - Consonants are letters other than `aeiou`, case-insensitive, and `y` **is** a consonant. The example `("Mary had a little lamb", 3) -> ["Mary", "lamb"]` forces this.
  - The result is the words (maximal non-space runs), in order, with exactly `n` consonants, as a `list`.
- **Excluded:** `n = 0`, because whether 0 is a "natural number" is ambiguous, and with multiple spaces the empty "words" from `split(' ')` would matter.

**P122 `add_elements`**
- **Inputs (87 tests):** `1 <= len(arr) <= 100` and `1 <= k <= len(arr)` (from the constraints). Ints include 0–9, 10–99, ≥ 100, −1…−99 and ≤ −100.
- **Expected:** the sum of the elements among the first `k` whose magnitude has at most two digits (`-99..99`).
  - The minus sign is not a digit, so `-12` *is* included.
  - Solutions using `len(str(x)) <= 2` therefore fail on two-digit negatives.

**P129 `minPath`**
- **Inputs (100 tests):**
  - N×N grids holding a permutation of 1..N², with N from 2 to 10.
  - `k` from 1 to 16, plus six cases with `k` from 17 to 40.
  - Includes grids with 1 placed on corners and edges, and all valid docstring examples.
- **Expected:** the lexicographically smallest length-`k` walk, as a `list`. This equals `[1, m, 1, m, …]`, where `m` is the smallest neighbour of 1; it is verified by brute force on small cases.
- **Timing:** polynomial solutions (greedy, DP, best-first search) pass. Exhaustive enumeration of all 4^(k−1) walks is not considered an acceptable implementation; it hits the 12 s limit.
- **Excluded:** non-permutation grids, N < 2, and k < 1.

**P140 `fix_spaces`**
- **Inputs (89 tests):**
  - Strings of letters, digits, `_`, `-`, `.`, `,`, `!` and spaces, including runs of 1–6 spaces at the start, middle and end.
  - Includes `""`, `" "`, `"  "`, `"   "`.
- **Expected:**
  - Every maximal run of > 2 spaces becomes a single `-`.
  - Every other space becomes `_`; a run of two spaces gives `__`, **including at the end of the string** (`"a  "` gives `"a__"`).
- **Excluded (ambiguous):**
  - Strings that contain both a 2-space run and a ≥ 3-space run. "If a string has more than 2 consecutive spaces, then replace all consecutive spaces with -" can be read as switching *all* runs to `-`.
  - Tabs and newlines ("spaces" means the space character).

**P142 `sum_squares`**
- **Inputs (74 tests):** lists of ints (empty, negatives, up to ±10^6).
- **Expected:**
  - Index % 3 == 0: the value is squared (index 0 included).
  - Index % 4 == 0 and not % 3: cubed.
  - Otherwise: unchanged.
  - The result is the sum of all entries.

**P148 `bf`**
- **Inputs (90 tests):**
  - All 64 ordered pairs of the eight correctly capitalised planet names, including identical pairs and reversed order.
  - Invalid names (`Pluto`, `Sun`, `Moon`, `""`, `Earthh`, `Jupyter`, …) in either position.
- **Expected:** a `tuple` of the planets strictly between the two orbits, ordered from the Sun outward.
  - The empty tuple `()` if either name is invalid or nothing lies between.
  - The docstring's `("Venus")` is read as the one-element tuple `("Venus",)`.
- **Rejected:** a list.
- **Excluded:** lowercase or whitespace-padded variants of real names (whether they are "correct planet names" is ambiguous).

**P150 `x_or_y`**
- **Inputs (93 tests):**
  - `n` from 0 to 62,710,561. Most are ≤ 10^5; there are a few primes and composites near 10^6, squares of primes (to catch an off-by-one sqrt bound), the Carmichael number 561, and squares of large primes.
  - `x` and `y` are distinct ints.
- **Expected:** `x` iff `n` is prime; 0 and 1 are not prime and give `y`.
- **Accepted speed:** O(n) trial division passes (≈ 0.2–0.7 s total).
- **Excluded:** negative `n` (outside the evident domain of primality; there is also a ring-theoretic reading of "prime" for negatives) and `x == y` (useless).
