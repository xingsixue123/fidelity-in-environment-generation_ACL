# Grader decisions — batch_2

## Layout

| path | purpose |
|---|---|
| `verifier.py` | `verify(task_id, code) -> "PASS" \| "FAIL"` (stdlib only, never raises) |
| `data/<TASK>.txt` | test inputs and expected outputs, one Python-literal file per task (`ast.literal_eval`) |
| `tools/gen_tests.py` | deterministic generator: reference implementations and input generators (re-creates `data/`) |
| `tools/selftest.py` | 145 hand-written correct and incorrect submissions, each with its expected verdict (all match) |

## How a submission is run (all tasks)

* The code is written to a fresh temp dir and executed by `sys.executable` in a **separate process**
  (own session/process group, stdin/stdout/stderr → `/dev/null`, `RLIMIT_AS` 4 GiB,
  `RLIMIT_CPU` ≈ timeout, no core dumps, `PYTHONHASHSEED=0`, BLAS threads = 1).
  On timeout the whole process group is SIGKILLed, and it is also killed after a normal exit.
* The program runs as module `solution` (`__name__ != "__main__"`), so `if __name__ == "__main__":`
  blocks (doctest runs, `input()` calls, demo prints) are **not** run. Top-level code outside such
  a guard does run. If it raises anything (including `SystemExit`), the result is **FAIL** (crash).
* **Prelude:** P019 and P028 have `from typing import List` above the signature in the problem
  statement. That line is executed in the submission's namespace first, so a submission that
  copies the stub's `List[...]` annotations without repeating the import still works. No other
  names are injected.
* The function is looked up by the name in the statement; if it is missing or not callable →
  FAIL. It is called once per test case. Every case's arguments are re-parsed from a literal, so
  if a submission mutates its arguments, later cases are not affected. The function body runs in a
  worker thread with a 256 MiB stack and recursion limit 20000, so ordinary recursive solutions are
  not penalised.
* The child process only computes results. It sends each return value back as type-tagged JSON
  (ints as hex, floats as `float.hex`, str / list / tuple / dict / set / None / bool). numpy scalars
  are unwrapped with `.item()`. numpy arrays and other objects become an "opaque" value that never
  compares equal, so an object with a spoofed `__eq__` cannot pass. The grader process compares
  every result with the expected value. **All** cases must match for PASS. Any exception in any
  call, a hang, a crash, `os._exit`, or a missing or oversized result file → FAIL.
* **Comparison** (`_eq`): the container type must match (list ≠ tuple; dict/list/str subclasses
  such as `Counter` are accepted). Expected `str` needs a `str`. Expected `bool` accepts
  `bool`/`numpy.bool_` or the ints 0/1 (same rule as Python's `==`, but `{}`, `None` or `[]` do
  not count as `False`). Expected `int` accepts an int or an equal finite float, but not a bool.
  Expected `float` accepts any non-bool number: exactly equal, or for P047 within a relative
  1e-9.
* **Time limits:** wall-clock limit per submission (all cases together) is 10 s for most tasks
  and 15 s for P043, P055, P075, P077, P107, P132. The slowest reasonable correct solutions I
  wrote (naive recursive `fib`, triple-loop `is_multiply_prime`, linear cube-root search) take
  0.3–1.4 s locally, so there is a ≥ 10× margin. A `verify` call takes about 0.05 s for a normal
  submission and at most about 20 s (when the timeout hits).
* All test data is fixed (seeded generator, stored in `data/`), so verdicts are deterministic.

## Per-task decisions

Notation: *domain* = the inputs I consider allowed by the statement (only such inputs are tested);
*expected* = how the reference answer is defined.

### P015 `string_sequence(n)` — 85 cases
* Domain: integers `n ≥ 0` (0…60 exhaustively, plus random/selected values up to 10000).
  Negative `n` is not tested because the statement does not say what it should return.
* Expected: `' '.join(str(i) for i in range(n+1))`. The result must be exactly this `str`:
  no trailing space, single spaces.

### P019 `sort_numbers(numbers)` — 197 cases
* Domain: zero or more of the words `zero`…`nine`, separated by single spaces, with no leading or
  trailing spaces. Duplicates are allowed. **The empty string is included** (a list of zero
  numerals) and must give `''`.
* Expected: the same words sorted by numeric value, joined with single spaces. Exact `str`.
* So a solution that drops duplicates (e.g. through a `set`), sorts alphabetically, or crashes on
  `''` FAILs.

### P028 `concatenate(strings)` — 123 cases
* Domain: lists (possibly empty) of arbitrary strings: empty strings, whitespace, non-ASCII,
  lists of up to 800 items. Expected: `''.join(strings)`, exact `str`.

### P035 `max_element(l)` — 145 cases
* Domain: **non-empty** lists of numbers, mostly ints (all-negative lists, duplicates of the
  maximum, single elements, big ints up to ±10²⁰), plus some float and mixed int/float lists,
  up to 1000 elements. The empty list is excluded because its maximum is undefined.
* Expected: `max(l)`. Compared numerically (`3` and `3.0` are equal). So initialising the
  running maximum with 0 FAILs on all-negative lists.

### P043 `pairs_sum_to_zero(l)` — 325 cases
* Domain: lists of ints, including `[]`, single elements, small-range random lists with many
  duplicates, and lists of about 400 large distinct values.
* Expected: True iff there are two **different positions** `i < j` with `l[i] + l[j] == 0`.
  "Two distinct elements" means two different list entries. The docstring example
  `[1, 3, 5, 0] → False` shows that one entry cannot be paired with itself. So **`[0, 0]` → True**,
  `[0] → False`, `[1, 1] → False`. (This is also the reading of the usual reference solution, a
  double loop over `i < j`.) As a result, a set-based solution that excludes 0 FAILs.

### P047 `median(l)` — 222 cases
* Domain: non-empty lists of ints (|x| up to 10⁶) or 2-decimal floats, both odd and even lengths,
  up to 1000 elements.
* Expected: the standard median. Odd length → the middle element of the sorted list. Even length →
  the mean of the two middle elements, `(a+b)/2` as a float.
* The docstring example `median([-10, 4, 6, 1000, 10, 20]) → 15.0` is wrong: the true median is
  8.0. That exact input is **not tested**, so neither 8.0 nor a hard-coded 15.0 is penalised
  there. The definition of "median" is what is graded.
* Comparison: numeric, relative tolerance 1e-9. `3` vs `3.0` and `statistics.median` vs a manual
  formula are both accepted. Integer division `(a+b)//2` FAILs.

### P053 `add(x, y)` — 113 cases
* Domain: ints only (as annotated), including negatives, zero, and big ints up to ±10³⁰.
* Expected: `x + y`, exact. A float-based sum fails on big ints, which is intended: the inputs are
  Python ints.

### P055 `fib(n)` — 30 cases
* Domain: `1 ≤ n ≤ 30`. The examples fix `fib(1)=1, fib(8)=21, fib(10)=55`, i.e. F₁ = F₂ = 1.
  `n = 0` is **not** tested: the statement only says "n-th", and both F₀ = 0 and "undefined" are
  defensible. The upper bound is kept at 30 so that the plain exponential recursion (a correct,
  common answer) finishes in well under 1 s. A side effect is that Binet-formula solutions,
  which are only exact up to n≈70, also pass.

### P064 `vowels_count(s)` — 278 cases
* Domain: non-empty words made of ASCII letters in mixed case: words ending in `y`/`Y`, words
  with `y` elsewhere, words without vowels, single letters. The empty string is excluded (not a
  word).
* Expected: the number of characters in `aeiouAEIOU`, plus 1 if the last character is `y` or `Y`.
  Matching is case-insensitive, as the example `"ACEDY" → 3` requires.

### P075 `is_multiply_prime(a)` — 99 cases
* Domain: `1 ≤ a ≤ 99`, tested exhaustively. The statement says a < 100. Zero and negatives are
  not tested, so naive factor loops don't hang on 0.
* Expected: True iff `a = p·q·r` for primes p, q, r that are **not necessarily distinct**, i.e. a
  has exactly 3 prime factors counted with multiplicity: 8, 12, 18, 20, 27, 28, 30, 42, 44, 45,
  50, 52, 63, 66, 68, 70, 75, 76, 78, 92, 98, 99. The statement says "3 prime numbers", not
  "3 distinct primes", and this is also the usual reference behaviour (8 → True). So a
  "distinct primes only" solution FAILs.

### P077 `iscube(a)` — 343 cases
* Domain: any integer, negative ones included (`iscube(-1) == True`). Tested: all cubes n³ with
  |n| ≤ 60, near-cubes n³±1, random |a| ≤ 10⁶, cubes and near-cubes of n up to 10⁴, and a few
  values up to 10¹⁸ (n up to 10⁶).
* Expected: exact integer test (does an integer `n` with `n³ == a` exist?).
* Why large values are included: the statement allows any integer, and the answer for 10¹⁵+1 is
  unambiguous. This catches float-tolerance checks (`abs(c - round(c)) < 1e-9`) and truncation
  (`int(64 ** (1/3)) = 3`). The standard `round(abs(a) ** (1/3)) ** 3 == abs(a)` is exact over
  this whole range, and so are binary search and a linear search up to the cube root (~1.4 s).
  An O(|a|) scan over `range(-|a|, |a|+1)` times out; I decided that is not an acceptable
  implementation for an unbounded integer input.

### P095 `check_dict_case(dict)` — 275 cases
* Domain: dicts whose keys are either **non-empty pure-ASCII-letter strings** (all lower, all
  upper, or mixed such as `"Name"`) or non-strings (ints, floats, `None`, tuples). The values are
  arbitrary and irrelevant. Keys with digits, `_`, spaces, or no cased letter at all (`"123"`,
  `""`) are **not tested**. For those, "string in lower case" is ambiguous: `str.islower()`,
  `k == k.lower()` and "all chars are lowercase letters" give different answers.
* Expected: `False` for `{}`. Otherwise True iff every key is a `str` and either all keys are
  lowercase or all keys are uppercase.
* Note: the well-known HumanEval reference solution `break`s after comparing the second key,
  so it returns True for `{"x":1, "y":2, "Z":3}`. That contradicts "all keys", so this grader
  FAILs it on purpose. Returning a falsy non-bool such as `{}` for the empty dict also FAILs.

### P107 `even_odd_palindrome(n)` — 1000 cases
* Domain: every `n` with 1 ≤ n ≤ 1000, as stated in the Note.
* Expected: `(even_count, odd_count)` of palindromes in [1, n] **inclusive** (the
  `range(1, n), inclusive` wording together with example `3 → (1, 2)`). The result must be a
  **tuple**, as stated; a list FAILs.

### P111 `histogram(test)` — 263 cases
* Domain: `''`, or lowercase letters `a`–`z` separated by single spaces (no leading/trailing or
  double spaces). Small alphabets are used so that ties are frequent.
* Expected: a dict of all letters with the maximal count, mapped to that count; `{}` for `''`.
  Compared as a dict (order irrelevant; `Counter`/`defaultdict` accepted).

### P116 `sort_array(arr)` — 219 cases
* Domain: lists of **non-negative** ints (including `[]`, duplicates, values up to 2⁴⁰, lists of
  1000 elements). The statement explicitly restricts the input to non-negative integers.
  **Negative numbers are not tested.** The docstring example with negatives cannot be
  reconciled with the rule.
* Expected: `sorted(arr, key=lambda x: (popcount(x), x))`: number of 1-bits ascending, ties by
  decimal value. The result must be a list.
* The docstring "examples" (`[1,5,2,3,4] == [1,2,3,4,5]`, `[1,0,2,3,4] → [0,1,2,3,4]`) contradict
  the written rule: by popcount, 3 and 5 come after 4. I grade the written rule, which is also
  what the original reference solution does. So plain `sorted(arr)` FAILs.

### P121 `solution(lst)` — 215 cases
* Domain: non-empty lists of ints, including negatives and large values.
* Expected: sum of the elements at **0-based even indices** that are odd. Oddness is
  mathematical (`x % 2 == 1` in Python), so `-3` counts. The examples fix 0-based indexing:
  `[5, 8, 7, 1] → 12`.

### P125 `split_words(txt)` — 328 cases
* Domain, three shapes plus `''`:
  1. tokens separated by **single spaces** (no leading/trailing/double spaces; tokens may contain
     commas and punctuation);
  2. no spaces, tokens separated by **single commas** (no empty pieces);
  3. no whitespace and no comma: letters (both cases), digits, punctuation.

  The only whitespace character used is the plain space. Tabs and newlines, repeated
  separators, and leading or trailing separators are excluded, because `split()` versus
  `split(' ')` versus `replace(',', ' ').split()` legitimately disagree on them.
* Expected: (1) `txt.split()`, (2) `txt.split(',')`, (3) the number of lowercase letters whose
  0-based alphabet index is odd (b, d, f, …, z), counting **every occurrence** (the standard
  example `"aaabb" → 2`). Uppercase letters do not count. `''` → `0`, since it has no whitespace
  and no comma.
* Lists must be lists of str; counts must be ints.

### P131 `digits(n)` — 1112 cases
* Domain: positive ints, all of 1…1000 plus random and selected values up to 40 digits.
* Expected: product of the odd digits, or 0 if no digit is odd.

### P132 `is_nested(string)` — 2352 cases
* Domain: strings of only `[` and `]`. All 2047 strings of length 0…10 are tested exhaustively
  (`''` included, answer False), plus 300 random strings of length 11–60 and some
  hand-picked ones.
* Expected: True iff the string has a **valid bracket subsequence** (not necessarily
  contiguous; "subsequence" is the statement's own word) in which some bracket is nested. That
  is equivalent to `"[[]]"` being a subsequence of the string. This reading reproduces all six
  docstring examples, and the generator cross-checks it against the original reference
  algorithm on every case (they agree).
* So solutions that only look for a contiguous `[[]]`, or that use greedy stack depth without
  requiring the enclosing pair to close, FAIL (e.g. `'[[]'` → False, `'[][]]'` → True).

### P160 `do_algebra(operator, operand)` — 399 cases
* Domain: 1–7 operators from `+ - * // **`; operands are non-negative ints (mostly ≤ 50, some up
  to 1000). The right operand of `**` is in 0…4, and values stay below 10⁶⁰. The docstring
  example and the classic examples (`['**','*','+'], [2,3,4,5] → 37`, `['//','*'], [7,3,4] → 8`)
  are included.
* Excluded: any input where evaluation divides by zero (`x // 0`, including `x // 0 ** k`).
  The statement gives no result for those.
* Expected: the value of the expression with Python semantics: usual precedence
  (`**` > `*`,`//` > `+`,`-`), `**` right-associative (`2**3**2 = 512`), `*`/`//`
  left-associative, floor division. `0 ** 0 = 1` may occur. The expected values come from an
  independent precedence evaluator, cross-checked with `eval`. The result must equal the exact
  int; a float is accepted only if exactly equal. Left-to-right evaluation, left-associative
  `**` and true division FAIL.

## Self-test summary (`python3 tools/selftest.py`)
* 145 submissions: correct variants in different styles (canonical, recursive, `Counter`,
  `statistics`, binary search, Binet, regex, `cmp_to_key`, …) → all PASS. Deliberately wrong
  variants (off-by-one, wrong reading, wrong type, crash, syntax error, wrong name, infinite
  loop, `sys.exit`/`os._exit`, memory hog, orphaned child process, spoofed `__eq__`) → all FAIL.
* Tested locally with Python 3.10 (no numpy available here). The code avoids version-specific
  features, and numpy return values are handled generically via `.item()` / type-module checks.
