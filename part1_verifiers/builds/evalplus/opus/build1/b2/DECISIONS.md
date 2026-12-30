# Grader decisions (batch spec_L0_b2)

Files:

| file | role |
|---|---|
| `verifier.py` | `verify(task_id, code) -> "PASS"/"FAIL"` (also `verify_detail` for debugging, and a CLI: `python verifier.py P015 sol.py`) |
| `tests_data.json` | test inputs and expected outputs per task (the data the verifier reads at runtime) |
| `build_tests.py` | deterministic generator for `tests_data.json`. Every expected value comes from a reference implementation and is checked against a second, independent implementation |
| `selftest/` | 133 hand-written submissions (correct, buggy, hostile) and a runner (`python3 selftest/run_selftest.py`) |

## General rules (all tasks)

**Execution.** A submission is never executed in the grader process.

- Each `verify` call writes the code to a fresh temp directory and runs it in a separate `sys.executable` subprocess:
  - own session/process group;
  - stdin, stdout and stderr redirected to /dev/null;
  - rlimits: 4 GiB address space, CPU = timeout + 5 s, 256 MiB file size, no core dumps;
  - `PYTHONHASHSEED=0`, numeric libraries limited to one thread.
- When the subprocess ends, or the wall-clock limit is reached, the whole process group is killed. The temp directory is then deleted.

**Loading the program.**
- The program is executed once with `__name__ == "__submission__"`. Code under `if __name__ == "__main__":` (demo code, `input()`, ...) therefore does not run.
- Top-level code does run. If it crashes, exits, or blocks on stdin, the verdict is FAIL.
- The function with the name given in the task must then exist and be callable.

**Calling the function.**
- The function is called positionally on every test input. Each call gets freshly built argument objects, so mutating the arguments is harmless.
- Every return value is encoded into a type-tagged JSON structure in the sandbox, and the parent process compares it. The parent never evaluates or unpickles anything that comes from the sandbox.
- numpy scalars are converted with `.item()` first, so `np.int64(3)` counts as `3`.

**Verdict.** PASS requires all of the following; anything else is FAIL:
- the program loads;
- the function exists;
- no test raises (including `SystemExit`, `RecursionError` and `MemoryError`);
- the process finishes within the time limit;
- every result matches.

**Comparison.**
- **Default: exact and type-aware.**
  - `int` must be `int`: `5.0` or `True` instead of `5` fails.
  - `bool` must be `bool`.
  - `str`, `list`, `tuple` and `dict` must have the right type and equal contents. A list instead of a tuple fails; dict key order doesn't matter, and dict subclasses such as `Counter` count as dicts.
  - Rationale: each statement specifies or shows the return type, and none of these tasks has a reasonable reason to return another type.
- **P047 only (median): numeric.** Any int/float (not bool) within `rel_tol = abs_tol = 1e-9` of the true median is accepted, so `3` and `3.0` are equivalent there.

**Time limits.**
- Tests are sized so that naive but correct solutions finish in about 3 s or less when run alone. Examples: exponential-recursion `fib`, an O(|a|) brute-force `iscube`, an O(n⁴) `is_nested`, and a triple loop over primes with trial division for `is_multiply_prime`.
- Timeouts are 10–20 s per task (table below). The overall `verify` call stays under ~25 s.
- A hang is FAIL.
- Inputs that would only separate "fast" from "slow but correct" solutions are deliberately avoided: no huge `n` for `fib`, and no huge `a` for `iscube`.

**Input domain.**
- Only inputs the statement allows are used.
- Where the statement is self-contradictory, I follow the explicit rule in the text over the examples (P047, P116).
- Where the statement is genuinely ambiguous, I either pick the literal reading (stated below) or leave the ambiguous inputs out.
- I deliberately do not test inputs outside the stated domain. Examples: negative numbers where the text says non-negative, `a >= 100` for P075, `n > 1000` for P107.
- Docstring examples are included as tests unless they are wrong.

**Robustness.** `verify` catches every exception and returns "FAIL". This covers unknown task ids, non-string code, missing data files and internal errors.

## Per-task decisions

| task | function | tests | timeout | cmp |
|---|---|---:|---:|---|
| P015 | string_sequence | 162 | 10 s | exact |
| P019 | sort_numbers | 220 | 10 s | exact |
| P028 | concatenate | 147 | 10 s | exact |
| P035 | max_element | 173 | 10 s | exact |
| P043 | pairs_sum_to_zero | 276 | 10 s | exact |
| P047 | median | 222 | 10 s | numeric |
| P053 | add | 153 | 10 s | exact |
| P055 | fib | 30 | 20 s | exact |
| P064 | vowels_count | 427 | 10 s | exact |
| P075 | is_multiply_prime | 99 | 20 s | exact |
| P077 | iscube | 2072 | 20 s | exact |
| P095 | check_dict_case | 246 | 10 s | exact |
| P107 | even_odd_palindrome | 1000 | 15 s | exact |
| P111 | histogram | 262 | 10 s | exact |
| P116 | sort_array | 240 | 10 s | exact |
| P121 | solution | 217 | 10 s | exact |
| P125 | split_words | 510 | 10 s | exact |
| P131 | digits | 2191 | 10 s | exact |
| P132 | is_nested | 2259 | 15 s | exact |
| P160 | do_algebra | 437 | 10 s | exact |

### P015 `string_sequence(n)`
- **Inputs:** integers `0 <= n`. Every `n` in 0..150 is tested, plus values up to 10000.
- Negative `n` is excluded: the statement doesn't say what should happen.
- **Expected:** `"0 1 ... n"` with single spaces and no leading or trailing space. `n = 0` gives `"0"`.

### P019 `sort_numbers(numbers)`
- **Inputs:** words from `zero`..`nine` joined by single spaces. Lists have 0–300 words, and repeats are allowed.
- The empty string (zero numerals) is included and must give `""`.
- No leading, trailing or double spaces are used: "space-delimited" doesn't say how those should be handled.
- **Expected:** the same words sorted by numeric value, joined by single spaces.

### P028 `concatenate(strings)`
- **Inputs:** lists of 0–5000 arbitrary strings. These include empty strings, whitespace, newlines and non-ASCII characters.
- **Expected:** `''.join(strings)`.

### P035 `max_element(l)`
- **Inputs:** non-empty lists, because the maximum of an empty list is undefined.
- Each list is either all `int` (including all-negative lists, single elements, repeated maxima and values up to ±1e20) or all `float`. List length is at most 2000.
- Mixed int/float lists are not used: with ties like `3` vs `3.0` the "element" would be ambiguous, and numpy up-casts the result.
- **Expected:** the maximum element itself, so it must be an `int` for int lists. Returning `float(max)` fails.

### P043 `pairs_sum_to_zero(l)`
- **Inputs:** lists of integers with length 0–1000. The empty list is included and must give `False`.
- **"Two distinct elements"** means two different positions in the list. So `[0]` gives `False` (an element can't pair with itself; this is also a docstring example), while `[0, 0]` and `[5, 0, -1, 0]` give `True`.
- Literal reading: the list holds two distinct elements whose sum is zero. Solutions that compare distinct *values* (for example, set-based with `x != 0`) fail on `[0, 0]`.

### P047 `median(l)`
- **Inputs:** non-empty lists of ints (|v| <= 1e6) or floats, with odd and even lengths up to 2000. Duplicates are allowed.
- **Expected:** the standard median. For an odd length it's the middle element of the sorted list. For an even length it's the mean of the two middle elements, computed with true division, so `[1, 2]` gives `1.5`.
- **Docstring contradiction:** the example `median([-10, 4, 6, 1000, 10, 20]) == 15.0` is wrong. The median of that list is `8.0`.
  - I follow "Return median" and leave that exact input out of the tests.
  - A solution hard-coding 15.0 for it is neither required nor checked.
- **Comparison:** numeric with 1e-9 tolerance, so int vs float doesn't matter here (numpy and statistics results are accepted).

### P053 `add(x, y)`
- **Inputs:** ints (type hints): small, negative, zero, and large (up to ±1e30).
- **Expected:** the exact integer `x + y`. A `float` result fails.

### P055 `fib(n)`
- **Inputs:** `1 <= n <= 30`, using the standard indexing F(1)=F(2)=1 and F(10)=55 (matching the examples).
- `n = 0` is excluded, because "n-th Fibonacci number" with `fib(1) = 1` leaves `fib(0)` unclear.
- The cap at 30 keeps textbook exponential recursion inside the limit. All 30 tests take about 0.4–1 s.
- **Expected:** an exact `int`.

### P064 `vowels_count(s)`
- **Inputs:** non-empty words made only of ASCII letters in any case (lower, UPPER, Capitalized, mixed). There are many words ending in `y`/`Y` and with `y` inside.
- The empty string and non-letters are excluded: "a string representing a word".
- **Expected:** count of `a e i o u` in either case (the example `"ACEDY"` gives 3). Add 1 if the last character is `y` or `Y`; a `y` elsewhere doesn't count.

### P075 `is_multiply_prime(a)`
- **Inputs:** every integer `1 <= a <= 99`.
  - The statement guarantees `a < 100`.
  - `a <= 0` is excluded because "number ... multiplication of primes" implies a positive number.
  - Values `>= 100` are out of domain and not tested.
- **Expected:** `True` iff `a` is a product of exactly three primes, *counting repeats*. So `8 = 2·2·2`, `12 = 2·2·3` and `27` give `True`; `30` gives `True`. Primes, 1, products of two primes, and products of four or more primes (16, 60, ...) give `False`.
- **Why repeats count:** "the multiplication of 3 prime numbers" doesn't require the primes to be different. Under the usual meaning, 8 is a product of three primes.
  - Solutions that demand three *distinct* primes fail (for example, on 8).
  - So do solutions that count distinct prime factors (for example, 60) or test ">= 3 factors".

### P077 `iscube(a)`
- **Inputs:**
  - every integer in [-1000, 1000];
  - `±n³` and `±n³ ± 1` for n ∈ {11, 12, 13, 17, 20, 25, 31, 42, 64, 100};
  - a few more cubes and non-cubes (1729, 46656, -117649, ...).
- In total |a| <= 1,000,001. Negative numbers and 0 are valid ("you may assume the input is always valid"; the examples include -1 and 0).
- Larger magnitudes aren't used, so slow-but-correct brute-force solutions finish. Float cube-root-with-`round` solutions are correct in this range. Float solutions that truncate (`int(64 ** (1/3)) == 3`) or break on negative numbers fail.
- **Expected:** `bool`.

### P095 `check_dict_case(d)`
- **Inputs:** dictionaries whose keys are either:
  - strings made only of ASCII letters (all-lower, all-UPPER, or mixed case like `"Name"`), or
  - non-string keys (`8`, `0`, `-3`, `1.5`, `None`, `(1, 2)`).
- The empty dict is included and must give `False`.
- **Not tested:** string keys with digits, underscores, spaces or no letters at all, such as `"a1"`, `"123"` or `""`. Whether such a key is "in lower case" is ambiguous, and `islower()` differs from `== lower()` on them.
- **Expected:**
  - `True` iff the dict is non-empty and either every key is a lowercase-letter string or every key is an uppercase-letter string.
  - Any non-string key gives `False`.
  - Values are irrelevant.
- **Note:** the canonical HumanEval reference solution stops checking after the second key, so it returns `True` for `{"a":1, "b":2, "C":3}`. My grader fails it, as the statement requires.

### P107 `even_odd_palindrome(n)`
- **Inputs:** every `n` in the stated range 1..1000.
- **Expected:** a *tuple* `(even_count, odd_count)` of palindromes in `[1, n]`, inclusive of `n` (example: 3 gives (1, 2)). A list fails ("return a tuple").

### P111 `histogram(test)`
- **Inputs:** lowercase letters separated by single spaces, 0–2000 letters. Small alphabets are used to create ties.
- `''` is included and must give `{}` (docstring).
- No leading, trailing or multiple spaces are used.
- **Expected:** a dict mapping every letter with the maximal count to that count. All tied letters are included.

### P116 `sort_array(arr)`
- **Inputs:** lists of **non-negative** integers (values 0..1e9, plus a few powers of two around 2^40), with length 0–2000.
- **Expected:** sorted ascending by the number of 1-bits in the binary representation, ties by decimal value, i.e. `sorted(arr, key=lambda x: (bin(x).count('1'), x))`. So `[3, 4]` gives `[4, 3]`.
- **Contradictions in the statement:**
  - All three docstring "examples" show a plain ascending sort. For example, `[1,5,2,3,4]` gives `[1,2,3,4,5]`, while the rule gives `[1,2,4,3,5]`.
  - One example uses negative numbers although the text says non-negative.
- I follow the explicit rule in the text, not the examples. The example inputs themselves are not used, and negative inputs are out of domain.
- So a plain `sorted(arr)` fails.

### P121 `solution(lst)`
- **Inputs:** non-empty lists of integers (including negative and large values), with length 1–5001.
- **Expected:** sum of the elements at even 0-based indices (0, 2, 4, ...) that are odd. This is fixed by the examples: `[5,8,7,1]` gives 12.
- Negative odd numbers count, because -3 is odd.

### P125 `split_words(txt)`
- **Inputs:** three families plus the docstring examples and `''`.
  1. **Contains spaces:** non-empty words joined by single spaces. Words may contain commas and punctuation, for example `"Hello world,!"` and `"a, b"`.
  2. **No whitespace but contains commas:** non-empty comma-free tokens joined by single commas.
  3. **Neither:** strings of letters (both cases), digits and punctuation.
- `''` must give 0: no whitespace and no commas, and zero letters.
- **Excluded as ambiguous:**
  - leading, trailing or consecutive spaces (`split()` vs `split(' ')`);
  - tabs and newlines (the reference solution only looks for `' '`);
  - leading, trailing or consecutive commas (whether empty fields should appear).
- **Expected:**
  1. The whitespace split. Spaces take precedence, so commas stay inside the words.
  2. The comma split.
  3. The number of *occurrences* of lowercase ASCII letters with odd alphabet index (b, d, f, ..., z). Uppercase letters, digits and punctuation don't count.

### P131 `digits(n)`
- **Inputs:** positive integers: every value 1..2000, plus random numbers with 4–40 digits and numbers made only of even digits.
- **Expected:** the exact integer product of the odd digits, or 0 if there are none.

### P132 `is_nested(string)`
- **Inputs:** strings made only of `[` and `]`: all 2047 strings of length 0–10, plus 200 random strings and some structured strings of length 11–40.
- The empty string is included and must give `False`.
- **Expected:** `True` iff some (not necessarily contiguous) **subsequence** is a valid bracket sequence with a nested bracket. That is equivalent to `"[[]]"` being a subsequence: indices `i<j<k<l` with `[ [ ] ]`.
- I take the statement's word "subsequence" literally. This agrees with all six examples and with the canonical solution.
- So `"[][]]"` gives `True`, while `"[[]"` and `"[["` give `False`.

### P160 `do_algebra(operator, operand)`
- **Inputs:**
  - 1–7 operators from `+ - * // **`, with `len(operand) == len(operator) + 1` (as stated);
  - operands are non-negative integers up to 10^4; in the random cases, exponents after `**` are at most 5;
  - hand-written cases include `2**10`, `10**30` and `1**100`;
  - the docstring example plus hand-written precedence and associativity cases.
- **Excluded:** inputs that would divide by zero, evaluate `0 ** 0`, or produce astronomically large powers.
- **Expected:** the value of the expression written in order, with Python's standard semantics:
  - `**` binds tightest and is right-associative, so `2 ** 3 ** 2 = 512`;
  - `*` and `//` come next, left-associative;
  - `+` and `-` come last, left-associative;
  - the result is an exact `int`.
- Evaluating left-to-right, using float division or `math.pow`, or treating `**` as left-associative all fail. With non-negative operands, `//` only ever sees non-negative operands, so floor vs truncation never matters.

## Testing done

`python3 selftest/run_selftest.py` runs 133 submissions:

- correct solutions, several per task, including slow-but-correct ones;
- typical buggy solutions (off-by-one, wrong type, wrong interpretation, crash on edge cases);
- hostile or broken programs:
  - syntax error, missing function, empty file, markdown fences;
  - infinite loops at import and inside the call;
  - `sys.exit` and `os._exit`;
  - reading stdin;
  - heavy printing;
  - a memory bomb;
  - lingering threads and forked children;
  - killing its own process group;
  - a generator return.

All verdicts are as expected, except the two cases that import numpy: numpy is not installed on the build machine (Python 3.10), so they can't load here. The numpy-scalar conversion path was checked with a stand-in module.

No stray processes or temp directories remain afterwards. The slowest correct solution takes about 3 s when run alone.
