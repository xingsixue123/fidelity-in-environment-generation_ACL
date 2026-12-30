# Grader decisions

## Files

| file | role |
|---|---|
| `verifier.py` | `verify(task_id, code) -> "PASS" \| "FAIL"` (plus `verify_detail`, which also returns the reason). Contains the trusted reference implementations, the per-task configuration, the subprocess runner and the comparison logic. |
| `tests.json` | Fixed test inputs (argument lists) for every task: 57–121 per task, 1,656 in total. |
| `gen_tests.py` | Generates `tests.json` (seeded, so regenerating it gives the same file) and checks every input with a per-task input-domain validator. The validators encode the domain decisions below. |
| `selftest.py` | Runs the grader on correct, subtly wrong and hostile programs (`python3 selftest.py`). All 96 cases get the expected verdict. Separately, 40 solutions (two per task) were written from the task statements alone, without seeing this grader; all 40 PASS. |

## How a submission is judged (all tasks)

1. **Expected outputs** come from the reference implementations in `verifier.py`, which run in the grader's own process
   on the grader's own inputs. The submission never sees them.
2. **Execution.** The program is written to a fresh temporary directory and run by a separate `sys.executable` process.
   The program text is executed as-is, with `__name__ == "__submission__"`, so code under
   `if __name__ == "__main__":` does not run. Nothing is injected: a program that uses `List` without importing it
   crashes and FAILs. The function is then looked up by the exact name in the statement and must be callable. Each test
   call gets freshly decoded arguments, so mutating them is harmless.
3. **Isolation and limits.** stdin, stdout and stderr go to `/dev/null`, so printing is harmless and `input()` sees EOF.
   Other limits:
   - The child runs in its own session, and the whole process group is SIGKILLed afterwards, so stray children and
     threads don't survive.
   - rlimits: 3 GiB address space, 25 s CPU, 128 MiB per file written, no core dumps. BLAS thread variables are set to 1.
   - The recursion limit is Python's default.
4. **Time limit.** 15 s wall clock for the whole run: interpreter start, loading the program and all of the task's tests.
   The references need under 0.2 s per task, so this is a margin of more than 50×. It rejects hangs and
   exponential-time algorithms, not polynomial ones that are merely slower; for example, an O(n²) `pluck` on the
   10,000-element inputs takes about 3 s and passes.
5. **Verdict.** FAIL if any of these happens:
   - a syntax error, or an exception (including `SystemExit`) while loading the program;
   - the function is missing or not callable;
   - the process dies or runs past the time limit;
   - any test call raises;
   - any output doesn't match.

   Otherwise PASS. `verify` never raises: any internal error gives FAIL.
6. **Output comparison.** Results are serialised in the child into a type-tagged form: `None`, bool, int, float, str,
   list, tuple; numpy scalars are converted with `.item()`; an ndarray, dict or other object is tagged as such. The
   comparison itself happens in the grader:
   - **str**: exact equality.
   - **list / tuple**: the container type must be the one the statement names. `List[...]` or "in a list" means list;
     "list of tuples" means a list of tuples; "return a tuple" means tuple. Then element-wise comparison. A numpy array
     never matches a list.
   - **bool** (P003): must be a real `bool` (`numpy.bool_` accepted). `0`/`1`/`None` are rejected because the statement
     says "return True / False".
   - **integer-valued answers**: compared by value. A Python or numpy int is accepted, and so is a float exactly equal to
     the expected integer. `bool` is rejected.
   - **float-valued answers** (P021, P045): `math.isclose` with per-task tolerances (below). Ints are accepted as numbers.
   - Custom objects, for example ones with an always-true `__eq__`, never match.

## Input-domain policy

A test input is included when the statement admits it, through its parameter types, stated constraints, wording or
examples, and the correct answer follows unambiguously from the statement. That covers natural edge values such as an
empty list where the statement allows one, `0`, negative numbers where integers are allowed, and maximum sizes.

An input is excluded when either of these holds:
- (a) it breaks an explicit or implied precondition, e.g. an all-equal list for `rescale_to_unit`;
- (b) the statement is silent on it and reasonable readings give different answers, e.g. whether `y` is a vowel, or
  how a negative number is written in base 3.

Every test set starts with the docstring examples. Hand-picked edge and trap cases follow, then seeded random cases.

## Per-task decisions

### P001 `separate_paren_groups`
- **Valid inputs:**
  - Strings over `(`, `)` and space whose parentheses form a concatenation of one or more balanced top-level groups.
  - Spaces may appear anywhere: between groups, inside groups, leading or trailing.
  - Groups may be adjacent with no space between them (`"()(())"`), since spaces are ignored anyway.
- **Excluded:** the empty or all-space string, because "a string containing multiple groups" presupposes at least one
  group. Also excluded: unbalanced strings and other characters.
- **Output:** a `list` of `str` groups with the spaces removed, in order, compared exactly.
- **Tests:** 76, including nesting 60 deep, `"()"*40` and random group structures with random spacing.

### P003 `below_zero`
- **Valid inputs:** any list of ints, including the empty list (→ `False`) and huge values (±10¹⁸).
- **Rule:** a balance of exactly 0 is not below zero. True is returned when the balance first goes below zero.
- **Output:** a `bool`.
- **Tests:** 101. They include long runs that dip below zero only at the last operation, or reach exactly zero.

### P021 `rescale_to_unit`
- **Valid inputs:**
  - Lists of at least 2 floats with max > min. If all values are equal, the transform the statement asks for doesn't
    exist, so such lists are excluded.
  - Magnitudes are at most about 10⁶, and the range is not tiny relative to the magnitude (≥ 1e-7 relative).
  - Duplicated minima and maxima, negative values, and integral floats are all included.
- **Output:** a `list` (a tuple or ndarray is rejected) of numbers. Each must be within `rel_tol=1e-6, abs_tol=1e-6` of
  `(x-min)/(max-min)`, so algebraically equivalent formulas pass. Rounding the output to a few decimals fails.
- **Tests:** 73.

### P044 `change_base`
- **Valid inputs:**
  - `x` is an int ≥ 0, including `0` and large values (10¹², 2⁶⁴, 3⁴⁰, 10¹⁸).
  - `base` is from 2 to 9: "less than 10", and base 1 has no positional representation.
- **Excluded:** negative `x`, since the statement gives no sign convention.
- **Expected:** the usual base-`b` digit string without prefix or leading zeros. `change_base(0, b)` is `'0'`, the
  representation of zero; an empty string is not a representation of any number.
- **Output:** compared as an exact `str`, so an int result fails.
- **Tests:** 121.

### P045 `triangle_area`
- **Valid inputs:** positive ints or floats for side and height. Zero and negative values are not lengths and are
  excluded.
- **Expected:** `a*h/2`, compared with `rel_tol=1e-9`, so `0.5*a*h`, `a/2*h` and similar pass.
- **What fails:** integer division, and rounding the output (e.g. to 2 decimals). An int is accepted when it equals the
  area, e.g. `6` for `6.0`.
- **Tests:** 65.

### P049 `modp`
- **Valid inputs:** `n` is an int ≥ 0, and `p` is an int ≥ 2.
- **Excluded:** `p = 1`. It's a degenerate modulus, and the statement's examples all use a proper modulus.
- **Sizes:**
  - `n` goes up to 10⁶, with most values ≤ 2·10⁴, so the straightforward O(n) loop that reduces mod `p` each step
    passes, as do `pow(2, n, p)` and exact big-int `2**n % p`.
  - Values with `n ≥ 1024` are included, which is "be aware of numerics": float-based `math.pow` overflows.
  - Moduli include powers of two, 2⁶⁴ and 2⁶⁴+1, Mersenne primes and 10⁹+7.
- **Output:** an int, compared by value.
- **Tests:** 99.

### P051 `remove_vowels`
- **Valid inputs:** ASCII strings made of letters, digits, punctuation, spaces, tabs and newlines, including `''`.
- **Vowels:** `a e i o u` in both cases. The example `'aaBAA' → 'B'` shows uppercase vowels are removed.
- **Excluded:**
  - Strings containing `y` or `Y`: the statement never says whether y is a vowel, and the examples don't settle it.
  - Non-ASCII text, where accented vowels are ambiguous.
- **Output:** compared as an exact `str`.
- **Tests:** 75.

### P068 `pluck`
- **Valid inputs:** lists of non-negative ints of length 0 to 10,000, with values up to 10¹².
  - The empty list (→ `[]`) is included because the statement explicitly covers it, even though the constraint says
    length ≥ 1.
  - Four inputs are at the maximum length of 10,000.
- **Output:** a `list` `[value, index]` for the smallest even value at its smallest index, or `[]`. A tuple is rejected,
  because the statement says "returned in a list".
- **Tests:** 73.

### P079 `decimal_to_binary`
- **Valid inputs:** ints ≥ 0, including `0` (→ `"db0db"`, the binary representation of zero) and large values (2⁶⁴+5,
  10³⁰).
- **Excluded:** negative numbers, since the format with a sign is unspecified.
- **Output:** compared as an exact `str`.
- **Tests:** 57.

### P087 `get_row`
- **Valid inputs:**
  - `lst` is a list of lists of ints. Rows may be empty, and `lst` may itself be empty.
  - `x` is any int, possibly negative and possibly absent from `lst`.
- **Output:** a `list` of `tuple`s `(row, col)`, ordered by row ascending and, within a row, by column descending.
  - A list of lists is rejected: the statement explicitly asks for a "list of tuples" and its examples show tuples.
- **Tests:** 59.

### P091 `is_bored`
"Sentence" and "word" are informal here, so the tests use only text whose answer is the same under every reasonable
tokenisation.
- **Included:**
  - The empty string (→ 0).
  - ASCII words separated by single spaces, with commas allowed after non-initial words.
  - Terminators `.`, `?` and `!`, alone or in runs (`...`, `?!`, `!!`), each followed by exactly one space or the end
    of the string.
  - A final sentence with or without a terminator.
- **What counts:** a boredom is a sentence whose first word is exactly `I`.
- **Discriminating cases included:**
  - Sentences that start with `It`, `Is`, `In`, `If`, `Ice`, `Idaho`, `Indeed`, `Iris`; none of these are boredoms.
  - `I` in the middle of a sentence, which is not a boredom.
  - All three delimiters.
- **Excluded as ambiguous:**
  - A sentence consisting only of `I` (`"I."`).
  - `I` glued to punctuation (`"I,"`, `"I'm"`).
  - Lowercase `i` as the first word.
  - Leading whitespace, newlines and quotes.
- **Output:** an int.
- **Tests:** 100.

### P097 `multiply`
- **Valid inputs:** any ints, including 0, negatives and values around ±10²⁰. Negatives are explicitly in scope
  (`multiply(14,-15)`).
- **Unit digit of `a`:** `|a| mod 10`.
  - The example `multiply(14,-15) == 20` rules out a signed unit digit (−5 would give −20).
  - The unit digit of −14 is 4, so `multiply(-14, 3) == 12`.
  - Implementations that use Python's `a % 10` get 6 for −14 and therefore FAIL on such inputs.
- **Output:** an int.
- **Tests:** 103.

### P108 `count_nums`
- **Valid inputs:** lists of ints, including empty lists, 0, negatives and ±10¹⁸.
- **Rule:** use the signed digit sum, where the first digit of a negative number is negative (−123 → −1+2+3). Count the
  elements whose sum is > 0. So `0`, `-11`, `-10`, `-5` and `-100` are not counted, while `-19` and `-123` are.
- **Output:** an int.
- **Tests:** 74.

### P117 `select_words`
- **Valid inputs:**
  - `s` contains only ASCII letters and spaces, as the statement says. It may be empty or all spaces, and may have
    multiple, leading or trailing spaces.
  - A word is a maximal run of letters.
  - `n` ≥ 1.
- **Excluded:** `n = 0`, because whether 0 is a "natural number" is convention-dependent.
- **Consonants:** letters that are not `aeiou`, case-insensitively. `y` is a consonant; this is fixed by the example
  (`"Mary"` has 3 consonants).
- **Output:** a `list` of the matching words in order, with duplicates kept.
- **Tests:** 81.

### P122 `add_elements`
- **Valid inputs:**
  - `arr` has length 1–100. Elements are ints, including negatives, 0 and values up to ±10⁶.
  - 1 ≤ k ≤ len(arr).
- **"At most two digits":** `|x| ≤ 99`, because a minus sign is not a digit. So −99 and −10 count; −100 does not.
- **Output:** an int.
- **Tests:** 78.

### P129 `minPath`
- **Valid inputs:** an N×N grid with N ≥ 2 holding a permutation of 1..N², and k ≥ 1. N goes up to 20 and k up to 100.
- **Answer:** `[1, m, 1, m, ...]` of length k, where `m` is the smallest edge neighbour of the cell holding 1.
  - The path must start at 1, the global minimum.
  - From 1, the smallest step is to `m`.
  - From `m`, stepping back to 1 is always possible and always smallest.
- **Output:** a `list` of ints.
- **Speed:** polynomial solutions (greedy, or lexicographic DP over cells) pass in about 0.1 s. Exhaustive enumeration of
  all 4^(k−1) paths times out; the statement places no bound on k, and the tests use k up to 100.
- **Tests:** 57.

### P140 `fix_spaces`
- **Valid inputs:** printable ASCII strings, possibly empty or all spaces. They may contain `-` and `_` themselves.
- **Rules:**
  - A run of 1 or 2 spaces becomes the same number of `_`.
  - A run of 3 or more spaces becomes a single `-`. "More than 2 consecutive spaces ... replace all consecutive spaces
    with -", and the example `" Example   3" → "_Example-3"` shows a single dash.
- **Excluded:** tabs and newlines, which are not "spaces".
- **Output:** compared as an exact `str`.
- **Tests:** 84.

### P142 `sum_squares`
- **Valid inputs:** lists of ints, including the empty list and negatives.
- **Rule:**
  - If the index i is a multiple of 3, square the element; index 0 counts, so it is squared.
  - Otherwise, if i is a multiple of 4, cube it.
  - Otherwise leave it unchanged. Then sum everything.
- **Output:** an int.
- **Tests:** 76.

### P148 `bf`
- **Valid inputs:**
  - All 64 ordered pairs of the eight exactly-capitalised names, plus pairs containing clearly invalid names: `"Pluto"`,
    `"Sun"`, `"Moon"`, `""`, `"Earthh"`, `"Vulcan"`, `"Ceres"`, `"Makemake"`, `"Planet"` and `"Terra"`.
  - Any invalid name → `()`.
  - The same planet twice → `()`, since no orbit lies strictly between.
  - Reversed arguments → still sorted by proximity to the Sun.
- **Excluded:** case or whitespace variants such as `"earth"` or `"Earth "`, because it is unclear whether they are
  "correct planet names".
- **Output:** must be a `tuple`, because the statement says a tuple is returned. The example's `("Venus")` is read as the
  one-element tuple `("Venus",)`.
- **Tests:** 86.

### P150 `x_or_y`
- **Valid inputs:**
  - `n` is an int ≥ 0. `0` and `1` are not prime, so they give `y`.
  - `x` and `y` are distinct ints.
- **Included:** small primes and composites, squares of primes (to catch an off-by-one √n bound), Carmichael numbers, and
  primes and composites up to about 10⁶. A plain O(n) trial-division loop still finishes in time.
- **Excluded:** negative `n`; primality is defined for natural numbers and the statement's examples are positive.
- **Output:** compared by value with `x` or `y`.
- **Tests:** 118.
