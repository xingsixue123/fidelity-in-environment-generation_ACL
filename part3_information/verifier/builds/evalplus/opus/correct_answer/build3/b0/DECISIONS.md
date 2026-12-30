# Grader decisions

## Files

| file | role |
|---|---|
| `verifier.py` | `verify(task_id, code) -> "PASS" / "FAIL"` (also `explain(...)` for debugging, and a CLI: `python3 verifier.py P051 sol.py --explain`) |
| `tests.json` | test inputs and expected outputs for every task (read via `os.path.dirname(__file__)`) |
| `build_tests.py` | deterministic generator of `tests.json` (fixed seeds). It has its own oracle per task, checks each oracle against the docstring examples, and, where a statement is ambiguous, asserts that the competing readings agree on every input it emits. |
| `selftest/` | my checks: `run_refs.py <dir>` (grades a directory of `<task>.py` answers), `variants.py` + `run_variants.py` (86 correct and incorrect programs with their expected verdicts), `slow_correct.py` |

## How a submission is run (all tasks)

* The code runs in a fresh subprocess: `sys.executable -I _runner.py <tmpdir>`. It gets its own session or process group and a temporary working directory, which is deleted afterwards.
  stdin, stdout and stderr all point to `/dev/null`. The runner reports results through a private duplicate of the original stdout pipe, and the report is tagged with a random nonce. Anything the submission prints is therefore ignored and cannot be confused with a result.
* rlimits: address space 4 GiB, CPU 20 s, file size 64 MiB, no core files. The environment sets `*_NUM_THREADS=1` so that numpy stays small.
* **Time limit: 15 s wall clock for the whole test set of a task.** On timeout the whole process group is killed and the verdict is FAIL. Correct solutions, including naive quadratic or loop-based ones, need 0.01–0.3 s. Only exponential searches or hangs hit the limit.
* The code is executed as module `solution` (`__name__ != "__main__"`, so `if __name__ == "__main__":` blocks do not run). The function is looked up by the name given in the statement. Helpers, imports and printing are all allowed. The recursion limit is raised to 20000.
* Each test call receives a deep copy of its arguments, so mutating an input does not affect later tests and is not penalised.
* The child sends back only a *type-tagged* encoding of each return value: none, bool, int, float, str, list, tuple, or other. Numpy scalars map to bool, int or float. Exceptions are reported per test.
  The **comparison happens in the grader process**, and the child never sees the expected values.
* FAIL if any of these happens: syntax error, error or `SystemExit` while loading, missing or non-callable function, any exception on any test, timeout or crash, missing or garbled report, any mismatch. PASS only if every test matches.
* `verify` catches every exception internally and returns FAIL. An unknown `task_id` or empty code returns FAIL.

### Output comparison

* Default (**exact**) mode: the result must equal the expected value **including the container and scalar types the statement shows or names**.
  * A list is not interchangeable with a tuple. The element types inside containers are checked as well.
  * `bool` does not count as an int, and an int does not count as a bool.
  * An integer result must be an `int` (numpy integers allowed), not a float like `16.0`. This follows the doctest-style examples, which show `16`, `3`, `False`, and so on.
* **approx** mode (P021, P045): numbers may be int or float, compared with `math.isclose(rel_tol=1e-9, abs_tol=1e-9)`. Containers must still match exactly (P021 must return a `list` of the right length). NaN and inf never match.

### Overall policy on edge cases

I follow the problem statement literally on every input it allows. For a few tasks the well-known HumanEval "canonical" solution disagrees with the statement on legal edge inputs: P044 `x=0`, P097 negative numbers, P122 two-digit negatives, P140 exactly two trailing spaces, and P150 `n <= 0`. On those inputs I grade against the statement, so such canonical-style programs **FAIL**.
The reference answers I was given follow the statement on exactly these inputs, which is consistent with this choice.
Inputs where the statement itself admits several reasonable readings are **left out**. Where the ambiguity is subtle, `build_tests.py` implements every reading and asserts that they agree on every generated input.

## Per-task decisions

Below, "+ random" means seeded random cases on top of the listed hand-written ones. All docstring examples (fixed where they are wrong) and the original HumanEval test inputs (where valid) are included.

### P001 `separate_paren_groups` (167 tests, exact)
* Valid inputs: strings over `'('`, `')'`, `' '` whose non-space characters form a concatenation of balanced top-level groups. This includes `""` and all-space strings (expected `[]`), adjacent groups with no separating space, spaces inside groups, leading and trailing spaces, depth up to 25, and a 60-group input.
* Expected: a `list` of the top-level groups with spaces removed, in order of appearance.

### P003 `below_zero` (220 tests, exact)
* Valid inputs: any list of ints, including `[]`, which gives `False`. Many cases bring the balance to exactly 0 without going below it, which must be `False`. A few lists have about 2000 elements.
* Expected: a real `bool`. Returning `1`/`0` fails.

### P021 `rescale_to_unit` (160 tests, approx)
* Valid inputs: lists of ≥ 2 floats with **min ≠ max**. If all elements are equal, the requirement "smallest becomes 0 and largest becomes 1" cannot be met, so such lists are excluded.
  Magnitudes stay within about 1e5 so that any algebraically equivalent formula is accurate to 1e-9.
* Expected: a `list` of numbers `(x-min)/(max-min)`, tolerance 1e-9.

### P044 `change_base` (425 tests, exact)
* Valid inputs: `x >= 0` (int) and `2 <= base <= 9` ("base numbers are less than 10"). This covers every `x` in 0..40 for every base, and `x` up to about 1e20. Negative `x` and base < 2 are not allowed.
* Expected: a digit string without leading zeros. **`x = 0` gives `"0"`**, the representation of zero. An empty string is not a representation, so the canonical `while x > 0` solution fails.

### P045 `triangle_area` (149 tests, approx)
* Valid inputs: positive side and height, either int (1..1000) or float (0.01..500, up to 6 decimals), including mixed pairs.
* Expected: `a*h/2`, as int or float within 1e-9 relative. Floor division and rounding fail.

### P049 `modp` (155 tests, exact)
* Valid inputs: int `n >= 0` and int `p >= 1`. `p` is **not** required to be prime: composites such as 12, 999, 1024 and 2^64 are tested, so Fermat-style exponent reduction fails. `n` goes up to 100000.
* The single pair `(n=0, p=1)` is excluded. The answer is mathematically 0, but this degenerate case is the only place where the standard loop `r=1; repeat n: r=2r%p` is wrong, and I don't consider it a meaningful requirement.
* Expected: `int`. `math.pow` and float results fail.

### P051 `remove_vowels` (167 tests, exact)
* Valid inputs: ASCII strings with letters, digits, punctuation, spaces, tabs and newlines, including `""` and a 5000-character string. Non-ASCII text is excluded because it is unclear whether `é` is a vowel.
* Expected: the input with `aeiouAEIOU` removed. `y`/`Y` is **not** a vowel (docstring example `'zbcd'`, HumanEval `'ybcd'`).

### P068 `pluck` (169 tests, exact)
* Valid inputs: lists of non-negative ints. Length 0 is allowed (Example 3 and the text say so), and three lists have the maximum length of 10000. Values go up to 1e12.
* Expected: the `list` `[smallest even value, its first index]`, or `[]`. A tuple fails.

### P079 `decimal_to_binary` (116 tests, exact)
* Valid inputs: int `>= 0`, including 0 and values up to about 1e25. Negative numbers are excluded because the statement gives no format for them.
* Expected: `"db" + binary digits + "db"`. 0 gives `"db0db"`.

### P087 `get_row` (157 tests, exact)
* Valid inputs: jagged lists of int rows (empty rows and an empty outer list are allowed), int `x`, possibly negative. One case is 200×~100.
* Expected: a `list` of `(row, col)` **tuples**, rows ascending and columns descending within a row. A list of lists fails.

### P091 `is_bored` (265 tests, exact)
* Valid inputs: English-like text made of words and spaces, sentences ending with `.`, `?`, `!` (also `...`, `?!`, `!!`), one or two spaces after a delimiter, optionally no final delimiter, and no leading whitespace.
* Excluded because the statement is ambiguous for them:
  * a sentence that is only `I`;
  * `I` followed directly by punctuation, as in `I,` or `I'm`;
  * a lowercase `i`;
  * tabs and newlines;
  * a delimiter immediately followed by a letter;
  * leading whitespace at the start of the string.
* On every input, four readings must agree and the generator asserts it:
  * first whitespace token == `"I"`;
  * the canonical `re.split(r'[.?!]\s*')` with a `'I '` prefix check;
  * `strip().startswith('I ')`;
  * the regex `^\s*I\b`.
* Words that merely start with "I" (`It`, `In`, `Is`, `If`, `Ice`, `Idle`, `Indeed`) and an "I" in the middle of a sentence do **not** count.
* Expected: an `int`.

### P097 `multiply` (169 tests, exact)
* Valid inputs: any ints, including 0 and negatives up to ±1e12.
* The unit digit is the last decimal digit of `|n|`. The example `multiply(14,-15) == 20` shows that unit digits are non-negative. So `multiply(14,-17) == 28`.
  The canonical `abs(a % 10) * abs(b % 10)` gives 12 there and fails. `(a%10)*(b%10)` fails too.
* Expected: an `int`.

### P108 `count_nums` (161 tests, exact)
* Valid inputs: lists of ints (including `[]`, 0 and negatives with 1–10 digits).
* The signed digit sum negates only the leading digit of negative numbers (`-19` → -1+9 = 8 > 0, counted). Zero is not counted.
* Expected: an `int`.

### P117 `select_words` (223 tests, exact)
* Valid inputs: strings of ASCII letters and spaces (including `""`), with n from 0 to 6.
  * Consonant = letter not in `aeiou` (case-insensitive). **`y` is a consonant**, as the example "Mary" → 3 consonants requires.
  * Multiple, leading and trailing spaces occur, but only with `n >= 1`.
  * `n = 0` ("natural number" may include 0) is used only on single-spaced strings where `split()` and `split(' ')` give the same words. Empty "words" from repeated spaces are therefore never at stake.
* Expected: a `list` of words in order.

### P122 `add_elements` (160 tests, exact)
* Valid inputs per the constraints: `1 <= len(arr) <= 100`, `1 <= k <= len(arr)`, ints of any sign.
* "At most two digits" means `|x| <= 99`: the minus sign is not a digit, so −21 is included. The canonical `len(str(x)) <= 2` drops −10..−99 and fails.
* Expected: an `int`.

### P129 `minPath` (93 tests, exact)
* Valid inputs: N×N grids with 2 <= N <= 8 holding a permutation of 1..N², and 1 <= k <= 25.
  The invalid HumanEval grid `[[1,3],[3,2]]` is not used.
* Expected: a `list` of length k, the lexicographically smallest walk. It was computed by an exact DP over all walks and checked against the closed form `[1, m, 1, m, ...]`, where m is the smallest neighbour of 1.
* Exhaustive enumeration of all 4^k walks is correct in principle but cannot finish for these k (the original HumanEval tests already use k=12 on 4×4). It hits the time limit and fails.

### P140 `fix_spaces` (262 tests, exact)
* Valid inputs: strings of letters, digits and punctuation with runs of spaces anywhere (leading and trailing too), plus `""` and all-space strings. Only the space character is used, never tabs.
* A run of ≥ 3 spaces becomes `-`. Every other space becomes `_`, so 2 spaces become `__`, **trailing ones included**.
  The canonical HumanEval code turns two trailing spaces into one `_` and fails.
* Excluded: strings that contain both a run of exactly 2 spaces and a run of ≥ 3. The sentence "if a string has more than 2 consecutive spaces, then replace all consecutive spaces with -" could also be read as a global switch, and on all other inputs the two readings agree (the generator asserts this).

### P142 `sum_squares` (152 tests, exact)
* Valid inputs: lists of ints in −100..100, including `[]`, up to 30 elements.
* Index % 3 == 0 → square. Otherwise index % 4 == 0 → cube. Otherwise the value is unchanged. The result is the sum, as an `int`.

### P148 `bf` (90 tests, exact)
* Valid inputs: every ordered pair of the 8 correctly capitalised planet names (same planet → `()`), plus clearly invalid names (`"Pluto"`, `"Makemake"`, `"Sun"`, `""`, ...) in either or both positions.
  Case and whitespace variants such as `"earth"` and `"Earth "` are excluded as ambiguous.
* Expected: a **tuple** of the planets strictly between the two, ordered by distance from the Sun regardless of argument order. The docstring's `("Venus")` is read as `("Venus",)`. A list fails.

### P150 `x_or_y` (237 tests, exact)
* Valid inputs: any int n from −10 to 159, prime squares (25 … 10201), the primes 104729 and 999983, and random n up to 1e5. x and y are distinct ints.
* Primality uses the standard definition, so **0, 1 and negative n are not prime** and give y. The canonical `if n == 1` / `range(2, n)` code returns x for n <= 0 and fails.
* Expected: x or y exactly (an `int`).
