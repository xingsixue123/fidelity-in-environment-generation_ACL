# Grader decisions (batch_2)

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. It is self-contained and needs no data files.
`explain(task_id, code)` returns the verdict plus a description of the first problem found, and
`python verifier.py P047 file.py` prints that description.

## General decisions (all tasks)

**How a submission is run**
- The code is executed **exactly as submitted**: nothing from the prompt is prepended. A missing
  `from typing import List`, a leading stray line such as `python`, a syntax error, or a top-level exception
  means the program "could not be loaded", which is a FAIL. The reference grader did the same (see the
  examples for P015, P028 and P047).
- The code runs as a fresh module named `__submission__` (registered in `sys.modules`), so
  `if __name__ == "__main__":` blocks do **not** run. The entry point is looked up by name. If it is missing
  or not callable, the result is FAIL.
- Each verify call starts one subprocess (`sys.executable -c <runner>`). The runner gets the code and the test
  inputs (as Python literals) on stdin, then points fds 0, 1 and 2 at `/dev/null`. Printing, reading stdin
  and writing to stderr are therefore harmless; `input()` gets EOF.
- Results come back on a private fd as `repr` of the normalised return value. The parent parses them with
  `ast.literal_eval` and compares them itself. **Expected values never leave the grader process**, and
  objects with a rigged `__eq__` cannot pass.
- Normalisation of return values:
  - numpy scalars become Python scalars.
  - Subclasses of `int`, `float`, `str`, `list`, `tuple` and `dict` (for example `Counter`, `namedtuple`)
    become the base type. This mirrors Python `==` semantics, which the reference grader used.
  - Any other object (numpy arrays, custom classes, generators, ...) is FAIL.
- Every call gets a fresh copy of its arguments, so mutating an input does not affect later tests.
  Expected values are computed in the parent from separate copies.
- Child environment:
  - `PYTHONHASHSEED=0`, so verdicts are deterministic.
  - The working directory is a temporary dir, deleted afterwards.
  - Limits: `RLIMIT_AS` 4 GiB and `RLIMIT_FSIZE` 16 MiB.
  - A light reliability guard runs **after** loading the runner: destructive `os` functions,
    `shutil.rmtree`/`move` and `subprocess.Popen` are set to `None`. These are never needed for these tasks.

**Time limits**
- Each test call is limited to **4.0 s** via `SIGALRM`, the same value the reference grader reported
  ("time limit of 4.0 for this call").
- Loading the module is limited to 8 s.
- The whole child is limited to **24 s** wall clock. The parent kills the process group when that runs out,
  which also covers hangs inside C code (for example a huge `**`).
- The parent reads results as they stream in and kills the child at the **first** wrong answer, exception or
  timeout. Typical verify time is 0.05–0.2 s for correct code; the worst case is about 24 s.
- Test sizes are chosen so that any reasonable non-exponential solution needs well under a second in total.

**Verdict and comparison**
- The verdict is PASS only if every test call returns a value equal to the expected one. Any exception,
  timeout, crash, unparsable result or missing result is FAIL.
- Comparison uses plain Python `==`, as the reference grader did. So `1 == True` and `3.0 == 3` are accepted,
  but list ≠ tuple and `None` ≠ `False`.
- If the expected value is a `float`, the result must be an `int`/`float` (not `bool`) with
  `math.isclose(rel_tol=1e-7, abs_tol=1e-9)`.
- Test order: the original HumanEval-style tests come first, then the extra ("plus") inputs. This matches the
  order the reference grader's first failing calls suggest.
- Test inputs come from deterministic, seeded generators inside `verifier.py`. Expected outputs come from
  reference implementations written to the semantics below.
- The grader never raises: internal errors and unknown task ids give FAIL.

**Which inputs are tested**
- In general, only inputs the statement allows. The exception is where the graded examples show the
  reference grader deliberately going further (P043 `''`, P075 negatives, P116 negatives); I follow the
  reference there.
- Inputs whose correct answer is ambiguous in the statement are left out (see the per-task notes).

## Per-task decisions

| Task | Function | Valid inputs tested / semantics | Notes |
|---|---|---|---|
| P015 | `string_sequence` | n = 0..500 | `' '.join(str(i) for i in range(n+1))`. No negative n (not allowed). Max n kept at 500 so a correct recursive solution does not hit the recursion limit. |
| P019 | `sort_numbers` | `''`, and well-formed single-space-separated words with duplicates, 1–25 words | Sorted by numeric value. Includes the reference's failing cases (`'two two three ...'`, the reversed full list). No extra or odd whitespace (ambiguous). |
| P028 | `concatenate` | lists of 0–300 strings, including empty strings, unicode, whitespace and quotes | `''.join`. |
| P035 | `max_element` | non-empty lists of length up to 60: ints (all-negative included), floats, mixed int/float, big ints | Includes `[-1,-2,-3,-4,-5]` and the reference's 33-element sorted list, which kills exponential recursion. Lists stay short so linear recursion is fine. |
| P043 | `pairs_sum_to_zero` | int lists of length 0–40, **plus the string `''`** | "Distinct elements" means two different positions, so `[0, 0]` → True and `[0]` → False. The reference grader calls the function with `''` (expected False), so `''.sort()`-style code fails. I keep that test to match the reference. About 30 True and 45 False cases (the False lists are constructed). |
| P047 | `median` | non-empty lists of ints (length up to 50) or quarter-step floats | Sorted middle element. For even length, `(a+b)/2` as a float, so `[-10,4,6,1000,10,20]` → 8.0, as in the reference (the docstring's 15.0 is wrong). Float results use tolerance; odd-length results use `==`, so 3.0 is accepted for 3. |
| P053 | `add` | the 5 original pairs, 100 random pairs in 0..1000, negatives, 10**18, 2**70 | `x + y`. |
| P055 | `fib` | n = 0..100 | fib(0)=0 and fib(1)=fib(2)=1, as the reference requires fib(0)=0. Includes 63 (as in the reference) and 70–100, so naive exponential recursion times out and float Binet formulas (wrong from n=71) fail. |
| P064 | `vowels_count` | `''` and letter-only words with mixed case | Counts `aeiouAEIOU`, +1 if the last character is `y`/`Y`. `''` → 0 and `'why'` → 1, as in the reference. No spaces or punctuation (multi-word and "end of word" handling is ambiguous). |
| P075 | `is_multiply_prime` | the original tests (5, 30, 8, 10, 125, 105, 126, 729, 891, 1001), plus about 60 values in -98..99 | True iff a > 1 and a has exactly 3 prime factors counted with multiplicity (8 → True). 0, 1 and negatives → False; the reference uses -98. Values ≥ 100 appear only in the original tests, and all their prime factors are < 100. |
| P077 | `iscube` | ints from -(10**27) to about 10**30 | Exact integer cube test on \|a\|. Includes 987654321 and 99999999999999999999999999 from the reference, which kill linear and cube-root loops. Only inputs where the float formula `round(abs(a)**(1/3))**3 == abs(a)` is also exact are kept, so float-based solutions are not penalised. |
| P095 | `check_dict_case` | dicts with 0–6 keys of type str, int, float, None, tuple and bool | False if empty. Otherwise True iff all keys are `str` with `islower()`, or all are `str` with `isupper()`. Non-letter-only keys such as `'5'` or `''` are neither (the reference expects `{'p','5','a'}` → False). All keys are checked, not just the first two. |
| P107 | `even_odd_palindrome` | n in 1..1000 | (#even, #odd) palindromes in 1..n inclusive, returned as a **tuple** (a list is FAIL under `==`). |
| P111 | `histogram` | `''` and strings of single-space-separated lowercase letters, 1–25 letters | Dict of all letters with the maximum count. `''` → `{}`. Double spaces are not used (ambiguous with the original solution). |
| P116 | `sort_array` | lists of length 0–30 with non-negative ints, **all-negative lists** and a few mixed lists | `sorted(sorted(arr), key=lambda x: bin(x)[2:].count('1'))`, i.e. key (popcount(\|x\|), x). So `[-2,-3,-4,-5,-6]` → `[-4,-2,-6,-5,-3]`, as the reference expects, not the docstring's example. |
| P121 | `solution` | non-empty int lists, negatives included | Sum of odd values (`x % 2 == 1`, so -3 counts) at even 0-based indices. |
| P125 | `split_words` | strings with spaces (single, multiple, leading or trailing); comma-only strings without empty fields; strings without space or comma; `''` | If `' '` is in the string, return `txt.split()`. Else if `','` is in it, split on commas. Else count lowercase letters with odd alphabet index (b, d, f, ...); `''` → 0. Not tested (ambiguous): tabs or newlines without a space, and consecutive, leading or trailing commas. |
| P131 | `digits` | positive ints up to about 2**64 | Product of odd digits; 0 if there are none. n = 0 is not tested (not positive). |
| P132 | `is_nested` | bracket-only strings of length 0–16, plus fixed cases | True iff some **contiguous balanced** substring has nesting depth ≥ 2, i.e. some matched pair encloses another matched pair. This reproduces the reference's `'[][][]'` → False, so a "subsequence `[[]]` exists" reading is FAIL, as is the original HumanEval solution, which returns True on `'[][][]'`. Consistent with all 14 original tests. |
| P160 | `do_algebra` | 1–7 operators from `+ - * // **`, operands 0..12 (exponents 0..3), \|result\| ≤ 10**30, no division by zero | Python evaluation of the infix expression with normal precedence. `**` is right-associative (2**3**2 = 512); `//` and `-` are left-associative. |

## Check against the graded examples

All 60 example submissions in `examples/` get the same verdict as the reference grader. For every rejected
one, my grader also fails it on the same call, with two exceptions where the verdict is the same but the call
differs:
- P055 submission 2 times out on `fib(40)` rather than `fib(63)`.
- P047 submission 2 is reported as "function not defined" rather than `KeyError`.
