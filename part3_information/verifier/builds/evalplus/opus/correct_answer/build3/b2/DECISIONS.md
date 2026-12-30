# Grader decisions

Files:

* `verifier.py`: `verify(task_id, code) -> "PASS" | "FAIL"`. `verify_detailed` also returns a diagnostic dict, and `python3 verifier.py P053 file.py` prints the verdict and diagnostics.
* `tests_data/<task>.json`: the inputs and expected outputs.
* `tools/build_tests.py`: regenerates `tests_data/`. It uses fixed seeds and oracles written from the statements, not from any submission. It also asserts that every self-consistent statement example holds.
* `tools/selftest.py`: runs about 120 hand-written correct and incorrect programs, plus the reference answers, through the grader.

## How a submission is run

* The code is written to a fresh temporary directory and executed by a small runner under `sys.executable`. The runner is a separate process in its own session (process group):
  * stdin, stdout and stderr go to `/dev/null`;
  * the address space is limited to 4 GiB;
  * the recursion limit is raised to 10000.
* The program is executed as a module named `submission`, not `__main__`. Code under `if __name__ == "__main__":` therefore does not run, and top-level `print`s are harmless.
* A leading UTF-8 BOM is stripped first, as Python does for source files.
* All test inputs are parsed before the submission is loaded, and each call gets its own fresh objects. Mutating the arguments therefore cannot affect other cases.
* Results come back only as tagged JSON data: `int`, `float`, `bool`, `str`, `None`, `list`, `tuple`, `dict` or "other". All comparison happens in the grader process.
  * Subclasses of the built-in types are reported as the base type. For example, a `Counter` counts as a `dict`.
  * numpy scalars are converted with `.item()`, so `np.int64` becomes `int`, `np.float64` becomes `float` and `np.bool_` becomes `bool`.
  * numpy arrays, sets and any other type never equal an expected value.
* A wall-clock timeout covers the whole run, per task (see below). On timeout or completion the whole process group is SIGKILLed.
* Any of the following gives **FAIL**:
  * a syntax error;
  * an exception while loading the program, including `SystemExit` or `EOFError` from a top-level `input()`;
  * the function is missing or not callable;
  * any exception from the function on a test input;
  * the process dies;
  * a timeout;
  * any wrong answer.
* `verify` never raises: an unknown task id, non-string code or an internal error all give "FAIL".

## Output comparison (all tasks unless stated otherwise)

Comparison is type-strict:

* `bool` must be `bool`. Returning `1` or `0` instead of `True` or `False` fails.
* `int` must be `int`, not `float` or `bool`.
* `str` must be `str`.
* `list` and `tuple` are not interchangeable.
* Dicts are compared as sets of key/value pairs, ignoring order, and key types must match.

Floats are compared exactly except in P047 (see there).

## Several readings of one statement

When a statement is genuinely ambiguous, every reasonable reading is stored as a separate expected-output column. A submission passes if **all** its answers agree with **one** reading. Mixing readings across inputs fails. This applies to P043 and P132.

## Soft cases (P055, P077)

Here a correct but slow algorithm (naive recursion, a scan up to |a|) and a fast but numerically wrong one (float formulas, tolerance checks) can only be separated on large inputs. After the normal ("hard") cases pass, a second process runs the soft cases in order for a **3 s budget**:

* Every answer it returns must be correct, and an ordinary exception there fails.
* Cases it does not reach in time are ignored.
* `MemoryError` and `RecursionError` are treated like running out of time.

So slowness on big inputs is forgiven, but wrong answers on big inputs are not.

## Time limits

These are wall-clock limits for the whole hard-case run.

| Limit | Tasks |
|---|---|
| 10 s | P015, P019, P028, P035, P043, P047, P053, P064, P095, P111, P116, P121, P125, P131, P160 |
| 15 s | P055 (+3 s soft), P077 (+3 s soft), P107, P132 |
| 20 s | P075 |

The reference answers run in under 0.1 s per task. On the development machine, the slowest plausible correct programs take:

* about 1.4 s for P075 (the textbook triple loop over primes, run for all 1..99);
* about 0.4 s for P055 (naive recursive fib up to 30);
* about 4 s for P077 (linear scan from −|a| to |a|, including its soft budget).

The worst-case `verify` call is about 18–20 s.

## Per-task decisions

**P015 `string_sequence(n)`**
* **Inputs:** n = 0..60 and 99, 100, 101, 255, 500, 999, 1000, 2024. Negative n is excluded.
* **Expected:** `'0 1 ... n'` exactly: single spaces, no leading or trailing space.

**P019 `sort_numbers(numbers)`**
* **Inputs:** single-space-separated words from zero..nine, with duplicates and random lengths up to 14, plus the empty string. The empty string is a list of zero numerals and must give `''`.
* Multiple, leading or trailing spaces are not tested; the statement says "space-delimited".
* **Expected:** the same words sorted by numeric value, joined by single spaces.

**P028 `concatenate(strings)`**
* **Inputs:** lists of 0–40 strings (one list of 90), including empty strings, whitespace and non-ASCII characters.
* Lists are kept short because a recursive solution (like the reference) is legitimate.

**P035 `max_element(l)`**
* **Inputs:** non-empty lists of ints (small, negative-only, mixed, values up to 10^20) and some lists of floats. The empty list is excluded; the statement has no answer for it.
* **Expected:** the maximum element, with its type (int or float).

**P043 `pairs_sum_to_zero(l)`**
* **Inputs:** lists of integers, length 0–20, including the empty list and duplicates.
* **Ambiguity:** "two distinct elements" is accepted under both readings:
  * *positions*: two different indices, so `[0, 0]` gives True. This is the original intent.
  * *values*: two different values, so `[0, 0]` gives False.
* Seven inputs (multiple zeros and no other pair) separate the two readings, and a submission must follow one of them consistently. A single 0 never pairs with itself: `[1, 3, 5, 0]` gives False under both.

**P047 `median(l)`**
* **Inputs:** non-empty lists of ints (|x| ≤ 10^6) and floats, of odd and even length.
* **Expected:** the true median: the middle element, or the mean of the two middle elements for even length.
* The statement's example `median([-10, 4, 6, 1000, 10, 20]) = 15.0` is arithmetically wrong. The true median is 8.0, and that is what is tested.
* **Comparison:** numeric. Any `int` or `float` (not `bool`) within 1e-9 relative or absolute tolerance passes, so `3` versus `3.0` and `np.float64` are fine. Integer floor division for even lengths fails.

**P053 `add(x, y)`**
* **Inputs:** int pairs: small values, negatives, and values up to 10^30.
* **Expected:** an `int` equal to x + y. Floats are not tested, because the signature says `int`.

**P055 `fib(n)`**
* **Inputs:** hard cases n = 1..30. The examples fix F(1)=1, F(8)=21, F(10)=55. n = 0 is excluded because the indexing convention at 0 is not determined by the statement.
* **Soft cases:** n = 31..100, 120, 150, 200. Naive recursion is accepted through the soft rule. Float Binet formulas fail (they are wrong from n = 71), and so does anything that raises on large n.

**P064 `vowels_count(s)`**
* **Inputs:** non-empty words of ASCII letters in mixed case, with y/Y at the end, in the middle, alone, or repeated.
* **Expected:** case-insensitive count of a, e, i, o, u, plus one if the last letter is y or Y. The example `ACEDY → 3` fixes both case-insensitivity and a final uppercase Y.
* The empty string and non-letters are excluded ("a word").

**P075 `is_multiply_prime(a)`**
* **Inputs:** every a = 1..99. The statement says a < 100; 0 and negatives are excluded because they are not products of primes and some correct factorisation loops would never end on 0.
* **Expected:** True if a is the product of exactly three primes, counted with multiplicity: 8 = 2·2·2 and 12 = 2·2·3 are True. The statement does not ask for distinct primes, and the original benchmark tests use 8 → True.
* Must return a `bool`.

**P077 `iscube(a)`**
* **Inputs:** hard cases are all a in −300..300, ±(k³−1, k³, k³+1) for selected k ≤ 50, and ±1729 and ±4096 with neighbours.
* **Soft cases:** ±k³ and its neighbours for k up to 10^5 (|a| ≤ about 10^15), and 2^30, 2^31, 3^21, 2^45 and others.
* **Expected:** exact integer answer. Negative cubes count (−1 gives True) and 0 is a cube.
* Float solutions that `round` the cube root pass. Truncation (`int(a**(1/3))`), forgetting negatives (complex power) and tolerance checks (`isclose`, `< 1e-9`) fail.

**P095 `check_dict_case(d)`**
* **Inputs:**
  * the statement examples;
  * the empty dict, which must give False;
  * dicts whose keys are all lowercase or all uppercase ASCII-letter strings, which give True;
  * mixtures, where one offending key sits at any position (also beyond the second key);
  * mixed-case keys like "Name";
  * non-string keys (int, None, a tuple, a float).
* String keys contain letters only. Keys with digits, spaces or no letters at all are not tested, because `str.islower`, `k == k.lower()` and "every character is a lowercase letter" disagree on them.

**P107 `even_odd_palindrome(n)`**
* **Inputs:** n = 1..130 plus about 130 values up to 1000. The statement says 1 ≤ n ≤ 1000.
* **Expected:** a `tuple` (count of even palindromes, count of odd palindromes) over 1..n inclusive. A list fails.

**P111 `histogram(test)`**
* **Inputs:** single lowercase letters separated by single spaces, 1–25 tokens, with small alphabets to create ties; plus `''`, which must give `{}`.
* **Expected:** a dict of every letter with the maximum count. Dict subclasses such as `Counter` are accepted.

**P116 `sort_array(arr)`**
* **Inputs:** lists of non-negative integers (empty, duplicates, values up to 2^40). Negative numbers are excluded: the statement says "non-negative".
* **Expected:** sorted by number of 1-bits, then by value.
* The statement's `>>>` example outputs contradict its own rule. For instance, `[1, 5, 2, 3, 4]` must be `[1, 2, 4, 3, 5]` under the rule, and the negative example follows no consistent rule. The explicit rule is what is tested, so plain `sorted(arr)` fails.
* The result must be a `list`; returning None after an in-place sort fails.

**P121 `solution(lst)`**
* **Inputs:** non-empty lists of ints, including negatives (−3 is odd).
* **Expected:** sum of the odd values at 0-based even indices. The examples fix 0-based indexing.

**P125 `split_words(txt)`**
* **Inputs**, one group per branch of the rule:
  * *whitespace branch:* tokens joined by single spaces with no leading or trailing space. Tokens may contain commas, e.g. `"Hello world,!"` → `["Hello", "world,!"]`.
  * *comma branch:* no spaces; at least two non-empty fields separated by single commas.
  * *counting branch:* no spaces or commas; letters of both cases, digits and punctuation; plus `""`, which gives 0 by the rule.
* **Expected:** split on whitespace; otherwise split on commas; otherwise the count of lowercase letters b, d, f, …, z (odd alphabet index). Uppercase letters are not counted.
* **Not tested**, because "split on whitespace or commas" leaves these open: tabs and newlines, repeated or leading or trailing spaces, and empty comma fields.
* The result type matters: a `list` of `str`, or an `int`.

**P131 `digits(n)`**
* **Inputs:** positive integers: 1..120, assorted values, random values up to 10^25, a 29-digit number, and numbers made only of even digits or containing zeros.
* **Expected:** the product of the odd digits, or 0 if there are none.

**P132 `is_nested(string)`**
* **Inputs:** every string over `[` and `]` of length 0..10 (2047 strings), the examples, and 150 random strings of length 11–30.
* **Ambiguity:** two readings are accepted, and a submission must follow one consistently:
  * *subsequence* (literal, and the original intent): some subsequence is a valid bracket sequence with nesting, i.e. `[[]]` occurs as a subsequence;
  * *substring*: some contiguous balanced substring has depth ≥ 2. This is the reference answer's reading, and also what a stack-matching solution computes.
* The readings differ on 647 inputs, such as `'[[][]'`. Both satisfy every statement example. Literal-substring checks (`'[[]]' in s`) and solutions answering True for `'[[]'` fail.

**P160 `do_algebra(operator, operand)`**
* **Inputs:**
  * 1–7 operators from `+ - * // **`;
  * operands are non-negative ints up to 20;
  * exponents are 0–4, and at most two `**` in a row, with tiny bases;
  * no division by zero;
  * results are at most 2000 bits.
* Fixed cases cover precedence, left-associative `*` and `//`, right-associative `**` (`2 ** 3 ** 2 = 512`), `0 ** 0 = 1` and subtraction that goes negative.
* **Expected:** the value Python gives for the expression, which uses normal precedence (`2 + 3 * 4 - 5 = 9`, as in the statement). It must be an `int`, so `math.pow` or `/` fail.
