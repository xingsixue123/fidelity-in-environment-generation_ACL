# DECISIONS

Deliverable: `verifier.py` (single self-contained file, stdlib only) exposing
`verify(task_id, code) -> "PASS" | "FAIL"`. `verify_detail(task_id, code)` returns `(verdict, reason)` for debugging.
`python verifier.py P053 submission.py` prints the detailed verdict.

## 1. Evidence used

The only evidence about the reference grader is the 60 graded submissions in `examples/` (3 per task). `verifier.py` reproduces
all 60 verdicts (checked with `selftest/run_examples.py`). Test inputs and expected outputs are my own (seeded, deterministic);
they follow what the examples reveal about the reference grader's choices. Where the examples contradict the docstring, I follow the examples.

## 2. Execution model (all tasks)

* `verify` never executes submission code in its own process. It starts `sys.executable -I verifier.py --child TASK RESULT`
  in a fresh temp directory (own session/process group, stdin = the code, stdout/stderr = /dev/null, env stripped of `PYTHON*`).
  The child writes its verdict to a result file; a missing result (crash, segfault, `os._exit`, SIGKILL, hard timeout) is FAIL.
  The parent kills the whole process group afterwards and deletes the temp dir.
* The child builds all (input, expected) pairs **before** it touches the submission, then `exec`s the code in an empty
  namespace with `__name__ = "submission"` (so `if __name__ == "__main__":` blocks do not run). Nothing is pre-imported:
  `NameError: List` (missing `from typing import List`) or a stray first line such as `python` is a load error, which is
  FAIL (the examples show exactly that).
* The function is looked up by name (`KeyError('median')` in the examples = missing function = FAIL) and called positionally, once per
  case, with a deep copy of the arguments (in-place mutation of the input by a submission does not influence later calls
  or the comparison).
* Limits: 4.0 s per call (the examples show "time limit of 4.0 for this call"), 8 s for loading, 12 s total inside the child,
  16 s hard kill by the parent, address space 4 GiB, CPU 18 s. The per-call timeout is a repeating SIGALRM raising a `BaseException`
  (a submission that swallows it is stopped after about 0.6 s). Typical PASS takes 0.03-0.15 s, a hung submission about 4 s, worst case below 16 s.
* Output printed by the submission is ignored (stdout is /dev/null). Exceptions anywhere -> FAIL.
* Comparison: `out == expected` (so `5 == 5.0` and `True == 1` are accepted, `[1,2] != (1,2)`); when the expected value is a
  float (only P047), `math.isclose(rel=1e-9, abs=1e-9)`. The first failing case ends the run with FAIL.
* Exact complexity expectations come only from the examples: exponential recursion (P035, P055), linear scans up to ~1e9 or 1e8 (P077),
  and unbounded loops on `0` (P075) are FAIL because they exceed 4 s.

## 3. Per task

| Task | Entry | Inputs tested | Decisions |
|---|---|---|---|
| P015 | `string_sequence` | n = 0..15, 20, 31, 50, 99-101, 128, 200, 300 | `' '.join(map(str, range(n+1)))`. n <= 300 so plain recursion still works. |
| P019 | `sort_numbers` | `''`, single words, docstring example, duplicates, reversed, random up to 80 words | Words separated by exactly one space (no leading/trailing/double spaces tested). `''` -> `''`. Duplicates must be kept (example sub1 loses them). Result must be a string. |
| P028 | `concatenate` | `[]`, `['']`, whitespace/unicode strings, 2000 strings, random | `''.join`. Submissions that use `List` without importing it fail at load, as in the examples. |
| P035 | `max_element` | negatives only, singletons, duplicates, floats, ascending list of 33/40/250 (kills exponential recursion), descending 300, 500 random | Non-empty lists only. `max = 0` start value is wrong (example sub2). Depth <= 300 so linear recursion is accepted. |
| P043 | `pairs_sum_to_zero` | docstring cases, `[0, 0]` (True: two distinct *elements*, not values), `[0]`, `[]`, random small lists, lists of 50-200 and of 1000 elements, **`''`** | Two different positions with sum 0. The examples show the reference calls `pairs_sum_to_zero('')` and expects False (a solution that calls `l.sort()` is rejected with AttributeError), so `''` is tested and must give False. Input lists are deep-copied, so `l.sort()` on a real list is fine. |
| P047 | `median` | odd/even lengths, negatives, duplicates, floats, 1000/1001 elements | True median: mean of the two middle values for even length (8.0 for the docstring's second example, **not** the docstring's 15.0, the examples confirm 8.0). Float results compared with isclose. Odd length returns the element. Integer floor division for even lengths is wrong. |
| P053 | `add` | ints incl. 0, negatives, 1e18, 1e20 | `x + y`. |
| P055 | `fib` | n = 0..25, 63, 64, 80, 90, 100 | `fib(0)=0, fib(1)=1` (example: `fib(0)` expected 0, raising ValueError is FAIL). `fib(63)` expected 6557470319842, naive double recursion times out (as in the examples). Mid-range n (30-60) is deliberately skipped to keep slow-but-correct runs short; n=63 already separates exponential from polynomial solutions. |
| P064 | `vowels_count` | `''`, one-letter strings, docstring, words ending in y/Y, y inside words, upper/lower case, random letter strings | a,e,i,o,u (any case) always count; y/Y counts only if it is the **last character**. `''` -> 0 (example: IndexError is FAIL). Only plain letters/digits/hyphen/apostrophe inside words, no trailing punctuation or whitespace and no non-ASCII. |
| P075 | `is_multiply_prime` | every integer from -120 to 99 (plus a few repeats) | True iff the number is a product of exactly three primes (repetition allowed: 8, 12, 30, 45 ...). Negative numbers, 0 and 1 are False (example: `-98` expected False). `0` is included, so loops like `while a % p == 0: a //= p` that never end on 0 are FAIL. Values >= 100 are not tested (statement: a < 100). |
| P077 | `iscube` | -130..130, all cubes/non-cubes around 10^k, +-k^3 up to 3000^3, (1e9+7)^3 and +-1, 10^27/10^30, 987654321, 99999999999999999999999999 | Exact integer cube test, negatives allowed (`-1`, `-64` are cubes), `0` is a cube. The two huge non-cubes from the examples are included, so O(a) and O(cuberoot(a)) loops fail on time while binary search / Newton / `round(a ** (1/3))` pass. Cube roots up to about 1e9 are tested exactly; float based solutions are accepted as long as they are right on these. |
| P095 | `check_dict_case` | `{}`, docstring dicts, 1-6 keys, mixed case, non-str keys (int, None, tuple, float), keys that are digit strings (`'5'`), 100 cases | True iff dict non-empty and **every** key is a `str` and (all `islower()` or all `isupper()`). All keys are checked (the buggy "first two keys only" ground truth would accept `{'a':1,'b':2,'c':3,'D':4}`; the examples show the reference accepts the all-keys solution). Digit-only string keys are neither lower nor upper (example sub1: `{'p','5','a'}` expected False). Keys mixing letters and digits (`'a1'`), empty-string keys and `isalpha`-style subtleties are not tested. |
| P107 | `even_odd_palindrome` | n = 1..60, 99..123, 150, 200, 300, 500, 777, 998-1000, 30 random up to 1000 | Parity of the palindrome **value** (not digit count: example sub2). Returns a tuple `(even, odd)` (a list is FAIL). Range 1..n inclusive. |
| P111 | `histogram` | `''`, docstring, ties, single letters, random strings with 1-26 letters | Dict of all letters with the maximal count; `''` -> `{}`. Input: single lowercase letters separated by exactly one space (no leading/trailing/double spaces tested). Dict compared with `==` (order irrelevant, Counter accepted). |
| P116 | `sort_array` | docstring lists, `[]`, non-negative random, **negative** values, mixed | Sort by number of 1-bits, ties by value. For negative numbers the examples (expected `[-4,-2,-6,-5,-3]` for `[-2,-3,-4,-5,-6]`) show the reference ranks them by the popcount of `bin(x)` i.e. of `abs(x)`, ties by value. The docstring claim `[-6,-5,-4,-3,-2]` is therefore **not** accepted. Submissions that loop forever on negatives (`while n: n //= 2`) fail by timeout, as in the examples. Result must be a list. |
| P121 | `solution` | docstring, single elements, negatives, 1001-element list | Sum of elements at even 0-based indices that are odd (`x % 2 == 1`; negative odd numbers count). Non-empty lists only. |
| P125 | `split_words` | docstring, example from the report (`'Hello ,Helaabc123lo? rld  !'`), random space-separated (1-3 spaces, optional leading/trailing space), comma-separated, plain strings | If `' '` in text: `text.split()` (empty strings are not words; multiple spaces collapse, example sub1). Elif `','` in text: split on commas. Else: count of lowercase ASCII letters with odd alphabet index (b, d, f ...). `''` -> 0. Not tested because ambiguous/unknown: consecutive/leading/trailing commas, tabs/newlines, non-ASCII, all-space strings. Result list must be a `list`. |
| P131 | `digits` | 1..40, docstring, all-even numbers, numbers up to 1e12 and a few above | Product of odd digits, 0 if none. Positive n only. |
| P132 | `is_nested` | all 510 bracket strings of length 1..8, `''`, docstring + HumanEval strings, 60 random strings of length 9-26 | **Semantics follow the examples, not the classic ground truth:** True iff some matched bracket pair (stack matching; unmatched `]` skipped, unmatched `[` stay open) encloses another matched pair. Equivalent: a `[[` occurs before a `]]` that does not overlap it. `'[][][]'` is **False** in the examples (a solution accepting any subsequence `[[]]` or the classic "count opens vs closes" ground truth says True and is rejected). All docstring examples agree. A brute-force check over all 32,767 strings up to length 14 showed the matching, the regex and the "remove `[]` repeatedly" formulations are identical. |
| P160 | `do_algebra` | docstring, ~40 hand-written precedence cases, ~100 random cases (1-7 operators, operands 0..9 or 0..100, exponents <= 4) | Python precedence: `**` (right-associative) > `*`, `//` (left) > `+`, `-`. Expected `37` for `['**','*','+']`, `[2,3,4,5]` (example). Cases with division by zero or enormous powers are never generated. Left-to-right evaluation is FAIL. `eval` based solutions pass. |

## 4. Guesses and known limits

* Anything not in the statement and not revealed by the examples is not tested (see "not tested" notes above); I preferred to accept
  more behaviours than to reject on a guess, except for the evidence-backed decisions (P043 `''`, P075 negatives/0, P116 negatives, P132 `[][][]`).
* Results that merely compare equal (`1` for `True`, `5.0` for `5`) are accepted, like a plain `==` check.
* A submission whose result object overrides `__eq__` to always return True would be accepted (same as with any `==` based reference).
* A submission that hangs in a C call that ignores signals is stopped by the parent (16 s kill), still FAIL.
* The grader was developed on Python 3.10 without numpy; it uses only the standard library and works the same on 3.12.

## 5. How it was validated

* `selftest/run_examples.py`: the 60 graded example submissions -> 60/60 verdicts identical to the reference grader.
* `selftest/battery.py`: 126 hand-written correct variants (canonical solutions, regex, `statistics`, memoised, binary search, Newton, eval ...) and wrong ones
  (the typical bugs for each task), plus hostile programs (infinite loop, swallowed timeouts, memory bomb, `sys.exit`/`os._exit` at import, segfault, huge output,
  lingering threads/atexit, background process, syntax error, empty file) -> all got the intended verdict.
* `selftest/refcheck.py`: the reference implementations against every expected value that appears in the statements and examples,
  `_icbrt` exactness, and the P160 evaluator against Python's `eval` on ~18k random expressions.
