# Grader decisions (batch_2)

## Files

- `verifier.py`: `verify(task_id, code) -> "PASS" | "FAIL"`. `verify_detail()` returns the verdict plus a reason.
  `python3 verifier.py P053 file.py` grades one file.
- `data/<task>.txt`: the hidden tests, stored as a Python literal `{"func": name, "tests": [[args_tuple, expected], ...]}`.
- `tools/gen_tests.py`: the reference implementation and input generator for each task. It is deterministic
  (seeded) and regenerates `data/`.
- `tools/selftest_examples.py <examples_dir>`: re-grades the 60 graded example submissions. Result: **60/60 verdicts
  agree with the reference grader**, and most fail on the same call the reference reports.
- `tools/selftest_adversarial.py`: about 45 hand-written correct, subtly wrong and hostile submissions.

## General decisions (all tasks)

**What the reference grader is.** The tasks are HumanEval problems. The graded examples show a HumanEval+-style
reference:
- It runs the original HumanEval test calls first, keeping their expected values even where those contradict the
  docstring: `median([-10,4,6,1000,10,20]) == 8.0`, and `sort_array` with negative inputs
  (`[-4,-2,-6,-5,-3]`, `[1,2,4,3,5]`).
- It then runs extra "mutated" inputs, such as `pairs_sum_to_zero('')`, `is_multiply_prime(-98)`,
  `iscube(10**26-1)`, `vowels_count('')`, `fib(0)` and `fib(63)`.
- It uses corrected ground truths where the HumanEval canonical solution is buggy. Examples: `vowels_count('') == 0`,
  and `is_nested('[][][]') == False`.

My tests are ordered the same way: the original HumanEval asserts first, then docstring examples, the inputs seen in
the graded examples, hand-picked edge cases and seeded random inputs. All expected values come from my own reference
implementations in `tools/gen_tests.py`. These were checked against every HumanEval base assert and every value
shown in the examples.

**Sandbox.**
- Each `verify` call runs the submission in a fresh `sys.executable -B -c <harness>` subprocess. The subprocess has its
  own session and process group (killed with `SIGKILL` afterwards), a temporary working directory,
  `PYTHONHASHSEED=0`, one BLAS thread and a 4 GiB address-space limit.
- If the code mentions numpy, the harness imports numpy before the memory limit is set.
- stdin, stdout and stderr of the submission go to `/dev/null`. The verdict travels over a private duplicated file
  descriptor and is prefixed with a random nonce, so anything a submission prints cannot be mistaken for a verdict.
- Code is executed with `__name__ == "__submission__"`, so `if __name__ == "__main__":` blocks do not run.

**Load failures = FAIL.** Each of these fails the submission:
- syntax error;
- any exception at module level, including `NameError` from a stray `python` line or from `List` used without
  `from typing import List`, and `SystemExit`;
- module-level code running longer than 8 s;
- the function missing or not callable.

These match the reference ("could not load", `KeyError('median')`).

**Time limits.**
- 4.0 s per test call, the same as the reference ("time limit of 4.0 for this call"). It is enforced with
  `setitimer`, which keeps re-raising every 50 ms so that a bare `except:` cannot swallow it.
- 20 s total budget for all calls of one submission.
- 26 s hard wall-clock kill of the child. This covers hangs inside C code or swallowed timeouts.

A normal `verify` call takes 0.05 to 0.5 s.

**First failure stops.** Any exception raised by a call, a timeout, or a wrong value means FAIL.

**Output comparison** follows Python `==` semantics, the way a plain `assert out == expected` grader would. The
returned value is first normalised to plain builtin data:
- int, str, list, tuple and dict subclasses become their base type. So a `Counter` result compares as a dict, and
  custom `__eq__` methods cannot fake a match.
- numpy scalars become `.item()`. `Fraction` and `Decimal` become int or float.
- Anything else is treated as opaque and never equal to the expected value.

Comparison rules:
- `list` versus `tuple` does **not** match, as with `==`. So P107 must return a tuple and P116 and P125 must return
  lists.
- `True == 1` and `3 == 3.0` are accepted, as with `==`.
- When the expected value is a float (only P047), `|out-exp| <= 1e-6 + 1e-7*|exp|` is accepted.

**Inputs are fresh per call**, so a submission that mutates its argument (for example `l.sort()`) is not penalised
for that. Expected values were computed before grading.

## Per-task decisions

| Task | Function | #tests | Valid inputs used / expected-value semantics |
|---|---|---|---|
| P015 | string_sequence | 34 | `n` from 0 to 1000 (0, 3, 10 first). `' '.join(map(str, range(n+1)))`. n = 1000 is included because any non-negative n is allowed. A recursive solution that hits the recursion limit fails. |
| P019 | sort_numbers | 60 | `''` gives `''`. Words from zero to nine, separated by a single space; duplicates are included (`'two two three ...'`). No double, leading or trailing spaces, because the statement says "space-delimited". |
| P028 | concatenate | 44 | Lists of str, including `[]`, empty strings, whitespace and unicode, up to 100 items. |
| P035 | max_element | 57 | Non-empty lists up to about 100 elements: negatives, all-negative (`[-1,...,-5]`, where a `max = 0` start fails), the 33-element list from the examples (exponential recursion times out), large ints and a few float lists. |
| P043 | pairs_sum_to_zero | 95 | Lists of ints, including `[]`, `[0]` → False and `[0, 0]` → True ("distinct" means distinct positions). **`''` (an empty string) is included with expected False**, because the reference grader calls it. Submissions that call `l.sort()` or `l.copy()` on it fail, as in the reference. |
| P047 | median | 58 | Non-empty int and float lists, odd and even lengths. Odd length returns the middle element; even length returns `(a+b)/2` as a float. The base test expects **8.0** (not the docstring's 15.0). Float tolerance as above. |
| P053 | add | 132 | The HumanEval asserts plus the 100 random pairs in 0..1000, then negative and big ints. |
| P055 | fib | 31 | `n` from 0 to 100, with `fib(0) = 0` and `fib(1) = fib(2) = 1`. This includes 63 (exponential recursion times out, as in the reference) and n ≥ 71, where Binet's float formula is no longer exact (so it fails, deliberately: the result is wrong). |
| P064 | vowels_count | 73 | Alphabetic, mixed-case words. aeiou in either case count; 'y'/'Y' counts only as the last character. `''` gives 0 (the reference's corrected ground truth; `s[-1]` without a guard fails). `'why'` gives 1. No non-letter characters, so "end of the word" is unambiguous. |
| P075 | is_multiply_prime | 46 | True iff `a` is a product of exactly 3 primes counted with multiplicity (`8 = 2·2·2` → True). Base tests include values ≥ 100 (125, 105, 1001 True; 126, 729, 891 False). Extra inputs are below 100, as the statement says: all 22 three-prime products, other values, 0, 1, and negatives (`-98` from the reference). Negatives, 0 and 1 give False. The count is kept small so that the naive O(100³) triple loop stays far below the total budget (about 7 s). |
| P077 | iscube | 79 | Any int, including negatives and 0. Exact integer cube test. Includes `987654321` and `99999999999999999999999999`, so linear searches time out as in the reference. Perfect cubes go up to 10^15 and near-cubes (k³±1) only up to k = 100. This keeps the usual `round(abs(a)**(1/3))**3 == abs(a)` and reasonable float-tolerance approaches correct; extreme float-precision traps such as `2**63` were removed on purpose. |
| P095 | check_dict_case | 83 | True iff the dict is non-empty, every key is a `str`, and either all keys satisfy `str.islower()` or all satisfy `str.isupper()`. So `'5'` and `''` count as neither, matching the reference's `{'p','5','a'}` → False, and `'first_name'`/`'abc1'` count as lower case. **Every key is checked**: the HumanEval canonical solution effectively checks only the first two keys (`{'a','b','C'}` → True). I follow the statement, so submissions that copy that bug fail. Non-str keys used: int, float, None, tuple. |
| P107 | even_odd_palindrome | 39 | `1 <= n <= 1000`, range 1..n inclusive. Returns a **tuple** `(even, odd)`. |
| P111 | histogram | 54 | `''` gives `{}`. Otherwise single lowercase letters separated by single spaces, as the statement describes. Returns a dict of every letter with the maximal count. |
| P116 | sort_array | 57 | The original asserts, including negatives: the key is the number of 1s in `bin(x)` (that is, of `abs(x)`), ties broken by value, so `[-2..-6]` → `[-4,-2,-6,-5,-3]`. Then non-negative lists (up to 2^40), mixed-sign lists and `[]`. Bit-counting loops that never terminate on negatives time out, as in the reference. |
| P121 | solution | 57 | Non-empty int lists including negatives. Sum of the elements at even 0-based index whose value is odd (`x % 2 == 1`, so negative odd numbers count). |
| P125 | split_words | 97 | If the text contains `' '`, return `txt.split()`, so runs of spaces and leading or trailing spaces produce no empty strings (the reference's `'Hello ,Helaabc123lo? rld  !'`). Otherwise, if it contains `','`, split on commas. Otherwise count the lowercase letters with even `ord` (b, d, f, ...). `''` gives 0. **Ambiguous inputs are avoided**: comma-only strings never have empty fields (`'a,,b'`, leading or trailing comma), because the reference passed a `txt.split(',')` solution. No tabs or newlines, and no non-ASCII. |
| P131 | digits | 58 | Positive ints (no 0) up to about 20 digits. Product of the odd digits; 0 if there are none (`2468` → 0). |
| P132 | is_nested | 93 | Strings of `[` and `]` only, `''` included. **True iff some contiguous balanced substring has nesting depth ≥ 2.** Equivalently, when brackets are matched with a stack, some matched pair encloses another pair. This is the corrected ground truth the reference demonstrates (`'[][][]'` → False). The HumanEval canonical solution, which looks for the subsequence `[[]]`, returns True there and therefore FAILS, exactly as the reference failed such a submission. |
| P160 | do_algebra | 80 | 1 to 7 operators from `+ - * // **`; operands are non-negative ints. Expected = Python evaluation of the infix expression, so normal precedence and a right-associative `**` (`2**3**2 = 512`). No division by zero; exponents ≤ 3 and bases ≤ 9 after `**`; \|result\| ≤ 10^60. |

## Known residual risks

The reference's extra inputs are not available, so mine are a reconstruction. The places where my verdict could
differ from the reference are the deliberate choices above:
- n = 1000 in P015;
- n up to 100 in P055;
- `''` in P043;
- leading and trailing spaces in P125;
- consecutive `**` in P160;
- all-keys checking and keys such as `'first_name'` in P095;
- 0 in P075 (a `while a % p == 0` loop hangs on it).
