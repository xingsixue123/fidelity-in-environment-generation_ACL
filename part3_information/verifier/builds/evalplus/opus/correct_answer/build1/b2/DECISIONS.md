# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. It needs no data files. All test inputs are
generated deterministically, using a fixed string seed per task, the first time a task is graded. The expected
outputs come from trusted reference implementations inside `verifier.py`, which the grader process runs on its
own inputs only. Submitted code never runs in the grader process.

## How a submission is run

* Each `verify` call creates a fresh temporary directory and writes a small harness script, the pickled test
  inputs and the submission into it. It then runs `sys.executable -B _harness.py` in its own session (process
  group), with stdin, stdout and stderr connected to `/dev/null`.
* The harness sets resource limits before running any submitted code: 4 GiB address space, a CPU-time
  backstop, 256 MiB file size and no core dumps. It also lifts the int/str digit limit.
  * The child environment sets `PYTHONHASHSEED=0` and the BLAS thread counts to 1, so numpy can be imported
    under the memory limit.
* The submission is `exec`'d as a module named `solution`, which is registered in `sys.modules`. Because
  `__name__ != "__main__"`, `if __name__ == "__main__":` blocks (doctest runs, `input()` demos) do not run.
  Code at module level does run. An exception at load time, including `SystemExit` and an `EOFError` from a
  top-level `input()`, means FAIL. So does a missing or non-callable function name.
* Each test calls the function on a **deep copy** of its arguments, so mutating the inputs is allowed. Each
  result is written as a type-tagged JSON line to a results file. The grader decodes this JSON itself; it never
  unpickles anything produced by the child.
  * ints are written in hex, so very large values are transferred exactly.
  * numpy scalars are mapped to bool, int or float.
  * Any other type (generators, sets, ndarrays, custom objects, …) is "opaque" and never equals an expected
    value.
* When the harness finishes it calls `os._exit`, so stray non-daemon threads don't keep it alive. The grader
  then kills the whole process group, including any processes the submission started, and deletes the
  temporary directory.
* `verify` never raises. Any internal error, bad argument or unknown task id gives `"FAIL"`. Task ids are
  matched case-insensitively after trimming whitespace.

## Time limits and the two test suites

* **Core suite** (required): all tests run in one child process with a **15 s wall-clock** limit. Correct
  solutions normally finish in well under 0.5 s; the slowest plausible correct solution I tried, the
  HumanEval-style triple loop for P075, took about 1.3–2.2 s. PASS requires all of the following:
  * the module loads;
  * every test returns a value (no exception);
  * every value matches;
  * the child finishes before the limit.
* **Large-input suite** (only P055, P077 and P132): a second child process with a **5 s** limit. Efficiency is
  not graded on these inputs. A timeout, a `RecursionError` or a `MemoryError` is tolerated, but **any value
  that is returned must be correct**, and any other exception means FAIL. This lets correct but slow programs
  pass (naive recursive `fib`, linear-scan `iscube`, brute-force `is_nested`). It still rejects programs that
  are only correct for small inputs, such as Binet's formula with floats, int64 overflow, or float-tolerance
  cube checks.
* Worst case per call is about 15 s + 5 s + process start-up. A typical call takes 0.05–0.4 s.

## Output comparison (`_match`)

* `bool` expected: a `bool` with the same truth value. The ints `0`/`1` are also accepted. `None` is **not**
  accepted for False.
* `int` expected: an `int` (not `bool`) equal to it, or a finite `float` exactly equal to it (`55.0` for 55).
* `float` expected: an int or float within `rel_tol = abs_tol = 1e-9`.
* `str` expected: must be a `str` and match exactly. No whitespace normalisation, so trailing spaces fail.
* `list` / `tuple` expected: the same kind of container (a list is not accepted for a tuple or the other way
  round; subclasses such as namedtuple are fine), the same length, and matching elements.
* `dict` expected: a dict (subclasses such as `Counter` are fine) with the same keys and matching values. Key
  order does not matter.

## Per-task decisions

**P015 `string_sequence(n)`**
* Inputs: integers `n` with `0 ≤ n` (0..100 plus a few up to 3000). Negative `n` is not tested.
* Output: the exact string `'0 1 … n'`, with no trailing space.

**P019 `sort_numbers(numbers)`**
* Inputs: number words separated by single spaces, with no leading or trailing spaces; repeated words are
  allowed; length 0–14 words.
* The empty string `''` is a valid input and must give `''`. It is a space-delimited string with zero
  numerals, and the original task's tests include it.
* Output: the words sorted by numeric value, joined with single spaces. Duplicates are kept.

**P028 `concatenate(strings)`**
* Inputs: lists of 0–30 strings, one list of 200. Strings may be empty or contain spaces, punctuation and
  non-ASCII characters.
* Lists are kept ≤ 200 long because the reference solution is recursive, one level per element.

**P035 `max_element(l)`**
* Inputs: non-empty lists of ints (including negative and very large values) and some float lists. The empty
  list is not tested (there is no maximum).
* Comparison: numeric equality, so `[1, 1.0]` accepts either 1 or 1.0.

**P043 `pairs_sum_to_zero(l)`**
* Inputs: lists of 0–25 integers.
* "Two distinct elements" could mean distinct positions or distinct values. The only input where the readings
  disagree is a list with **two or more zeros**, so every test list has **at most one zero**. Index-based
  solutions, like the reference, and value-set-based solutions both pass.
* A single 0 does not pair with itself (docstring example `[1, 3, 5, 0] → False`).

**P047 `median(l)`**
* Inputs: non-empty lists of ints (and some floats).
* Output: the middle element for odd length; the mean of the two middle elements for even length.
  Comparison is numeric with 1e-9 tolerance, so `3`/`3.0` and `8`/`8.0` are all accepted.
* The docstring example `median([-10, 4, 6, 1000, 10, 20]) == 15.0` is **wrong**: the true median is
  `(6 + 10) / 2 = 8.0`. The grader tests that list with the expected value 8.0, as do the reference and the
  original task's tests.

**P053 `add(x, y)`**
* Inputs: integers, small and up to about 1e20, negative values included.
* Output: an exact int. A float is accepted only if it is exactly equal, so float arithmetic fails on large
  values.

**P055 `fib(n)`**
* Core inputs: `n = 1..27`, with F(1) = F(2) = 1, F(10) = 55.
* `n = 0` and negative `n` are **not tested**, because the sequence's indexing convention for 0 is not fixed
  by the statement.
* Large-input suite: n ∈ {71, 72, 75, 80, 90, 100, 150, 200, 300}. Values must be exact. A timeout or
  `RecursionError` there is tolerated.

**P064 `vowels_count(s)`**
* Inputs: non-empty ASCII words made only of letters, in mixed case.
* Vowels are a, e, i, o, u in either case. `y`/`Y` counts only as the last character (docstring example
  `"ACEDY" → 3`).
* The empty string is not tested: it is not a word.

**P075 `is_multiply_prime(a)`**
* Inputs: every `a` in `1..99`. The statement says `a < 100`; 0 and negative values are not tested.
* "Multiplication of 3 prime numbers" means **exactly three prime factors counted with multiplicity**, so the
  primes may repeat: `8 = 2·2·2` and `12 = 2·2·3` are True. This matches the reference and the original task's
  tests. Solutions that require three *distinct* primes FAIL.

**P077 `iscube(a)`**
* Core inputs:
  * every integer in −300..1100;
  * ±n³ and ±(n³ ± 1) for n ≤ 40;
  * 100 random values in ±70000.
* Large-input suite: ±n³ and n³ ± 1 for n up to 10⁶, plus random values up to ±1e18. Timeouts are tolerated
  there; wrong answers are not.
* Negative cubes are cubes: `iscube(-1) → True`. 0 is a cube.

**P095 `check_dict_case(dict)`**
* The empty dict gives False. Any non-string key gives False (int, float, tuple or None keys are tested in
  first, middle and last positions).
* All string keys must be lower case, or all must be upper case.
* Every string key in the tests is **non-empty and purely ASCII-alphabetic**: all lower, all upper, or mixed
  case. For such keys `str.islower()`, `k == k.lower()` and per-character checks all agree. Keys such as
  `"a1"`, `"first_name"`, `"123"` or `""` are not tested, because those readings disagree on them.
* All keys are checked, as the statement says. The original task's canonical solution only looks at the
  first two keys; that bug is not reproduced.

**P107 `even_odd_palindrome(n)`**
* Inputs: n from 1 to 150, every 7th value from 151 to 1000, and values around palindromes, including
  999 and 1000. The statement says `1 ≤ n ≤ 1000`.
* The range 1..n is inclusive (n = 3 gives (1, 2)).
* Output: must be a **tuple** `(even, odd)`; a list fails.

**P111 `histogram(test)`**
* Inputs: single lowercase letters separated by single spaces, plus the empty string (which gives `{}`).
* Output: a dict of every letter that has the maximum count, mapped to that count.

**P116 `sort_array(arr)`**
* Inputs: lists of 0–30 **non-negative** ints, values up to 2⁴⁰.
* Order: by the number of 1 bits, ties broken by value. This follows the prose of the statement. Output must
  be a list.
* All three docstring examples contradict the prose: they show plain sorting, and `[1,5,2,3,4]` sorted by
  1-bit count is actually `[1,2,4,3,5]`. The negative-number example also goes against "non-negative
  integers". These examples are therefore not used as written; `[1,5,2,3,4]` and `[1,0,2,3,4]` are tested
  with the values given by the prose. Negative numbers are not tested.

**P121 `solution(lst)`**
* Inputs: non-empty lists of ints, negative values included.
* Positions are 0-based ("even positions" = indices 0, 2, 4, …), as the examples show.
* "Odd" means `x % 2 == 1`, so −3 is odd.

**P125 `split_words(txt)`**
* Inputs are ASCII. The only whitespace character used is a single space.
* Whitespace rule: when a string contains spaces, they appear only singly and between non-empty tokens; there
  are no leading or trailing spaces.
* Comma rule: comma-separated strings have non-empty fields, with no leading, trailing or doubled commas.
* These restrictions remove the cases where `split()` vs `split(' ')`, `split(',')` vs dropping empty fields,
  and "`' '` only" vs "any whitespace" would give different answers.
* Rule order: whitespace first (`"Hello world,!"` → `["Hello", "world,!"]`), then commas.
* Otherwise the output is the count of lowercase letters b, d, f, …, z (odd order with a = 0). Uppercase
  letters, digits and punctuation are not counted. `""` → 0.

**P131 `digits(n)`**
* Inputs: positive integers from 1 up to 20-digit values.
* Output: the product of the odd digits, or 0 when there are none.

**P132 `is_nested(string)`**
* Inputs: strings made only of `[` and `]`, including the empty string.
* The statement can be read two ways, and the reference uses a different reading from the original task's
  canonical solution:
  * (a) "`[[]]` occurs as a **subsequence**" (canonical);
  * (b) "some pair of matched brackets encloses another pair", i.e. a contiguous balanced substring of depth
    ≥ 2 (the reference).
* Both readings agree with every docstring example, so **only inputs where (a) and (b) agree are tested**.
* Core tests: all strings of length 0–8, about 400 random strings of length 9–12, and the docstring and
  well-known examples, keeping only those where the readings agree.
* Large-input suite: 45 strings of length 15–60 where the readings agree, both True and False. Timeouts are
  tolerated there.

**P160 `do_algebra(operator, operand)`**
* Inputs:
  * 1–7 operators from `+ - * // **`;
  * non-negative operands, mostly 0–12, sometimes up to 1000;
  * exponents 0–5.
* Expected value: the Python evaluation of the infix expression, using normal precedence. `**` is
  right-associative (`2 ** 3 ** 2 = 512`). `0 ** 0 = 1`.
* Expressions that raise `ZeroDivisionError` are excluded. Results are limited to 12 000 bits; the largest
  result used has 231 digits.
* Floor division only ever sees non-negative operands, so there is no ambiguity between floor and truncation.
  `/` instead of `//` fails, and so does left-to-right evaluation that ignores precedence.

## Testing done

* All 20 reference answers PASS; each takes about 0.02–0.4 s.
* `selftest/cases.py` holds 100 hand-written submissions, run by `selftest/run_cases.py`, and all get the
  expected verdict:
  * alternative correct solutions, including the original task's canonical solutions, naive recursion,
    `statistics.median`, `Counter` and linear scans;
  * typical wrong solutions;
  * abusive programs: syntax errors, missing function, infinite loops, `sys.exit`/`os._exit`, a top-level
    `input()`, a memory hog, forked child processes, non-daemon threads, huge prints, stateful wrong answers
    and slow solutions.
* No processes or temporary directories are left behind.
* Running `verify` from 16 threads at once gives identical results.
* This machine only has Python 3.10 without numpy, so the grader was tested there. It uses only standard
  library features that are also in 3.12, and numpy scalar handling was checked with a stand-in module.
