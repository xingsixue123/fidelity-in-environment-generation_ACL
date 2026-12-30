# Grader decisions

Files:

* `verifier.py`: `verify(task_id, code) -> "PASS" | "FAIL"`. There is also `explain(task_id, code)`, a debug helper
  that returns the verdict plus the first failing call. You can also run it from the command line:
  `python verifier.py P001 sub.py`.
* `tests_data.json`: the hidden tests (inputs and the `repr` of each expected output) for all 20 tasks.
* `gen_tests.py`: the deterministic generator for `tests_data.json`. It contains the oracle implementations and the
  input generators.
* `selftest/`: checks I used during development.
  * `run_examples.py` re-grades the 60 graded example submissions and agrees on 60/60.
  * `run_cases.py` grades about 90 hand-written correct, buggy and hostile programs; all get the intended verdict.

## How the examples shaped the grader

The tasks are the HumanEval problems. The rejected examples show calls that come from HumanEval base tests and from
HumanEval+-style extra inputs: LLM-written sentences and mutated or concatenated strings. Several reveal the reference
oracle's choices where the statement is silent or where the original HumanEval canonical solution is buggy:

| example call | reference expects | consequence |
|---|---|---|
| `change_base(0, 3)` | `'0'` | x = 0 is tested; the answer is `'0'`, not `''` |
| `modp(0, 1)`, `modp(19, 2)` | `0` | p = 1 and p = 2 are valid inputs |
| `multiply(-6, -9)` | `54` | unit digit of a negative number = unit digit of its absolute value |
| `add_elements([-99, ...], 5)` | `-385` | "at most two digits" counts the digits of `abs(x)`; -99..99 qualify |
| `x_or_y(-2, 0, 1)` | `1` | negative n, 0 and 1 are not prime |
| `is_bored('I')` | `0` | canonical HumanEval semantics: a sentence counts only if it starts with `"I "` |
| `pluck([10000, 1, ...])` | `[10000, 0]` | large node values; fixed sentinels like 1001 are wrong |
| `select_words(<text with double spaces>, 0)` | no `''` words | words come from `str.split()`; runs of spaces do not create empty words |
| `fix_spaces('Hey    there!')` | `'Hey-there!'` | any run of more than 2 spaces becomes a single `-` |
| program starting with a stray `python` line | load failure | the whole program is executed; top-level errors fail it |

So the expected outputs come from spec-correct oracles. Where the statement is ambiguous, they follow the HumanEval
canonical behaviour.

## Harness (applies to every task)

* **Isolation.** Each `verify` call runs the submission in a fresh `sys.executable` subprocess, in a temporary
  directory, in its own session (the whole process group is killed afterwards). stdin, stdout and stderr go to
  `/dev/null`. Limits: address space 4 GB (`RLIMIT_AS`), file size 128 MB, no core dumps.
* **Loading.** The full program text is `exec`'d in a fresh module named `__solution__` (registered in
  `sys.modules`). `if __name__ == "__main__":` blocks therefore do not run, but all other top-level code does. A
  syntax error, any exception during loading (including `SystemExit`, or `EOFError` from `input()`), or more than
  5 s of loading is a FAIL. So is a missing or non-callable entry-point function.
* **Calls.** The entry point is called once per stored test, positionally, on freshly decoded arguments, so
  mutating inputs cannot leak between tests. Any exception (including `SystemExit` and `KeyboardInterrupt`) is a
  FAIL.
* **Time limits.**
  * Each call gets 3 s of wall-clock time, enforced by `SIGALRM` inside the child. Any recorded call time of 3 s
    or more also fails, which catches code that swallows the alarm.
  * A watchdog in the parent kills the child if no new result appears for 5 s (7 s while loading).
  * The whole run is capped at 25 s.
  * Correct solutions finish a task's suite in about 0.1 s, so only hangs, exponential algorithms or really
    inefficient code on the largest allowed inputs hit these limits.
* **Comparison.** The child serialises each return value to tagged JSON: None, bool, int (hex, no digit limit),
  float (`repr`), str, list, tuple, dict, Fraction and Decimal. numpy scalars are converted with `.item()`. Any other
  type, such as a numpy array, generator or custom object, becomes a placeholder that equals nothing. The parent
  decodes the value and compares it, so untrusted code never takes part in the comparison. It uses EvalPlus
  semantics:
  * PASS if `out == exp` under Python equality. So `1 == True` and `2 == 2.0` pass, while a list does not equal a
    tuple: `get_row` must return tuples, `bf` must return a tuple, `pluck` must return a list.
  * Otherwise, if the expected value is a float or a list or tuple of floats (tasks P021 and P045), the outputs must
    have the same container type and length. Each element must be a number with
    `|out - exp| <= 1e-6 + 1e-7*|exp|`.
  * Anything else is a FAIL.
* All tests must pass. `verify` catches every exception and returns "FAIL" when something goes wrong in the grader.

## Per-task decisions

Each task's tests are made up of:
* the HumanEval base assertions for that task, reconstructed from memory of the public benchmark (no download);
* every failing call shown in `examples/`;
* hand-picked edge cases;
* about 40–70 random inputs drawn from the valid domain described below.

There are 56–101 tests per task, generated with a fixed seed.

**P001 `separate_paren_groups`.** Valid input: only `(`, `)` and spaces, forming a concatenation of balanced
top-level groups. Spaces can appear anywhere, in any number, including leading and trailing. Groups can be adjacent
with no space between them (`'()()'` gives `['()', '()']`). The empty string and an all-space string are valid and
both give `[]`. Nesting depth goes up to about 11, and the largest input has 60 groups. Expected output: the groups
in order, with spaces removed.

**P003 `below_zero`.** Lists of ints, including the empty list, ranging from small to about 2000 elements. A balance
of exactly 0 is not below zero. Returning 0 or 1 instead of a bool is accepted, since it compares equal.

**P021 `rescale_to_unit`.** Lists of 2 to 1000 floats with magnitudes up to about 1e3 and max != min. Duplicates of
the min or max are allowed. Expected: `(x - min) / (max - min)`. Compared with the float tolerance above. The result
must be a list; a tuple or numpy array fails, while `ndarray.tolist()` passes. Rounding the results fails.

**P044 `change_base`.** x is an int >= 0, up to about 3^40 and 2^64. base is in 2..9 ("less than 10"; 1 and 10 are
never used). `change_base(0, b)` must return `'0'`. The result must be a str.

**P045 `triangle_area`.** a and h are positive ints or floats: no zeros, no negatives. Expected: `a * h / 2`,
compared with the float tolerance. Rounding fails, for example 18.375 vs 18.38.

**P049 `modp`.** n is in 0..100000 and p is in 1..about 1.8e19. Includes p = 1 (answer 0, even for n = 0) and
p = 2. Any correct method passes, including an O(n) loop or `2**n % p`. Recursion that is linear in n fails, because
it hits a `RecursionError` on the base test n = 1101.

**P051 `remove_vowels`.** Arbitrary ASCII text with newlines, tabs, digits and punctuation, up to 5000 characters.
Vowels are `aeiouAEIOU` only; `y`/`Y` is not a vowel (base test `'ybcd'`). Non-ASCII letters are never used.

**P068 `pluck`.** Lists of non-negative ints with lengths 0 to 10000. The empty list is included because it is a
base test, even though the constraint says the length is at least 1. Values go up to 10^12. Expected `[]` when there
is no even value, otherwise `[smallest even, first index]`. The result must be a list, and `None` fails. The
10000-element inputs reject quadratic-time solutions under the 3 s limit; the statement explicitly allows that size.

**P079 `decimal_to_binary`.** Ints >= 0, up to 2^100. `0` gives `'db0db'`. Negative inputs are never used.

**P087 `get_row`.** Jagged lists of small non-negative ints, plus one test with negative values. Rows may be empty,
and so may the outer list. Up to 100 rows. Expected: a list of `(row, col)` tuples sorted by row ascending, then
column descending. A list of lists fails.

**P091 `is_bored`.** Oracle: the HumanEval canonical `re.split(r'[.?!]\s*', S)`, counting sentences whose first two
characters are `"I "`. That makes the lone sentence `'I'` count 0, which the reference confirms. Inputs are English
sentences joined by `.`, `?` or `!` (sometimes doubled), followed by 0–2 spaces. Not tested, because these are
ambiguous and implementations legitimately differ on them:
* leading whitespace at the very start of the string;
* `I` followed by a tab, comma or apostrophe at the start of a sentence (`"I'm"`, `"I,"`).

Tested: `It`, `Is`, `In` and `Isaac` at the start of a sentence (not boredoms); `I` in the middle of a sentence (not
counted); a lowercase `i` at the start of a sentence (not counted, because the statement says the word "I"); and no
space after the delimiter (`'Hello.I am here'` counts 1).

**P097 `multiply`.** Any ints, including negatives and very large values. Expected:
`(abs(a) % 10) * (abs(b) % 10)`. The canonical `abs(a % 10)` is wrong for negatives, as `multiply(-6, -9)` = 54
shows.

**P108 `count_nums`.** Lists of ints, including negatives, 0 and values up to 10^12 in magnitude. The signed digit
sum gives the first digit of a negative number a minus sign, so -12 → -1 + 2 = 1.

**P117 `select_words`.** Strings of ASCII letters and spaces only. They may have multiple, leading or trailing
spaces, or be empty or all spaces. n is in 0..8, and 0 is tested. Words are `s.split()`. A consonant is any letter
other than a/e/i/o/u, case-insensitive, so `y` is a consonant (as the `"Mary"` example requires).

**P122 `add_elements`.** Each case satisfies 1 <= len(arr) <= 100 and 1 <= k <= len(arr). Values are ints in
±10000, including negatives. An element counts when `abs(x)` has at most 2 digits, i.e. -99..99.

**P129 `minPath`.**
* Grids are N×N with N from 2 to 15, filled with a permutation of 1..N², and k is in 1..100.
* The HumanEval base test `[[1, 3], [3, 2]]` is kept, even though it is not a permutation. The answer is still well
  defined.
* Expected: the lexicographically minimal walk, which alternates 1 and 1's smallest neighbour. For permutation grids
  this was cross-checked against a DP brute force.
* Exponential path enumeration fails on the time limit; with a 15×15 grid and k = 100, that is intended.

**P140 `fix_spaces`.** Strings of words, punctuation, `_` and `-`, with runs of 1–10 spaces anywhere, including
leading and trailing runs. Only the space character counts; tabs and newlines are never used. Expected:
* every run of more than 2 spaces becomes one `-`;
* every other space becomes `_`. This includes a trailing run of exactly two spaces, which becomes `__`. The original
  canonical solution's end-of-string quirk would give `_`; I follow the statement.

**P142 `sum_squares`.** Lists of ints (negatives included) with up to 40 elements. Index i % 3 == 0 → square;
otherwise i % 4 == 0 → cube; otherwise the value is unchanged.

**P148 `bf`.**
* All 64 ordered pairs of the eight correctly capitalised planet names are tested. The same planet twice gives `()`.
* Invalid names (`Pluto`, `Makemake`, `Sun`, `Moon`, `''`, misspellings) in either position give `()`.
* Differently capitalised real names (`'earth'`) are not tested, because "correct planet names" is ambiguous about
  case.
* The result must be a tuple, so `("Venus",)` and not `"Venus"`, which is what the docstring literally shows.

**P150 `x_or_y`.**
* n is any int from -20 to about 10^6. n < 2 is never prime, including 0, 1 and negatives.
* Squares of primes (9, 25, 49, …) and primes up to 999983 are included. They catch off-by-one errors in sqrt
  bounds.
* An O(n) trial division still runs within the limit.
* x and y are distinct ints wherever the random generator can arrange it.
