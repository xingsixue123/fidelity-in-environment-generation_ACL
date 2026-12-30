# DECISIONS — batch_2 grader

Deliverable: `verifier.py` → `verify(task_id, code) -> "PASS" | "FAIL"`. No data files are needed: the reference
implementations and test generators are inside `verifier.py` (seeded `random.Random`, so the tests are deterministic).

## How grading works (all tasks)

* The submission source is written to a fresh temp dir and run by a small runner in a **separate process**
  (`sys.executable`, own session/process group, stdin/stdout/stderr detached, cwd = the temp dir, `RLIMIT_AS` 3 GiB,
  `RLIMIT_CPU`, `RLIMIT_FSIZE`). The whole process group is killed at the end. The runner gets only the test
  **inputs**; the expected outputs stay in the grader process. The submission is executed as module `solution`
  (not `__main__`), so `if __name__ == "__main__":` demo/doctest blocks do not run.
* The required function is looked up by its name in the task file (`string_sequence`, `sort_numbers`, `concatenate`,
  `max_element`, `pairs_sum_to_zero`, `median`, `add`, `fib`, `vowels_count`, `is_multiply_prime`, `iscube`,
  `check_dict_case`, `even_odd_palindrome`, `histogram`, `sort_array`, `solution`, `split_words`, `digits`,
  `is_nested`, `do_algebra`) and called **positionally** with a deep copy of the arguments for every case (parameter
  names do not matter; mutating the argument does not matter and is not penalised).
* "FAIL" for: empty/non-str code, syntax error, exception while importing (including a failing top-level `assert`,
  `input()` on the closed stdin, `sys.exit`), function missing or not callable, **any** exception on **any** test
  case, any wrong value or wrong type on any case, timeout, crash (segfault, memory limit, `os._exit`). Markdown code
  fences around the code are *not* stripped (the README says `code` is the program source) → syntax error → FAIL.
* Timeout: 20 s wall clock for the whole run (25 s for P075, see there). Normal solutions need 0.02–0.3 s; the
  slowest *correct* solution I tried (classic triple loop for P075) needs ~7 s. A hang costs 20 s.
* Output comparison is **type-exact and value-exact** (an `int` is not accepted for a `bool`, a `float` not for an
  `int`, a `tuple` not for a `list`, ...), dicts are compared without regard to key order. Exceptions:
  numpy scalars are converted to the Python scalar first (so `np.max(l)` / `np.bool_` are fine; numpy *arrays* are
  not accepted where a list is expected), and P047 compares numerically (below). Because of the strict types a
  function that only prints, or returns `None`, fails.

The tests are deliberately a mix of the docstring examples, hand-made edge cases, exhaustive small ranges and seeded
random cases, so hard-coding the examples cannot pass.

## Docstring defects (the two places where the statement contradicts itself)

* **P047 `median`** — the docstring example `median([-10, 4, 6, 1000, 10, 20]) == 15.0` is wrong: sorted, the list is
  `[-10, 4, 6, 10, 20, 1000]` and the median is `(6 + 10) / 2 = 8.0`. I treat the prose ("Return median of elements
  in the list") as normative = the standard median (middle element for odd length, mean of the two middle elements
  for even length). A submission that special-cases the wrong example fails.
* **P116 `sort_array`** — the prose says: sort by number of ones in the binary representation (ascending), ties by
  decimal value, for *non-negative* integers. The three "examples" (`[1,5,2,3,4] -> [1,2,3,4,5]`,
  `[-2,-3,-4,-5,-6] -> [-6,...,-2]`, `[1,0,2,3,4] -> [0,1,2,3,4]`) are just plain ascending sorts, contradict the
  prose (e.g. `[1,5,2,3,4]` has ones-counts 1,2,1,2,1 → `[1,2,4,3,5]`), and use negative numbers that the prose
  excludes. I grade the **prose** (key = `(popcount, value)`); a plain `sorted(arr)` FAILS. Negative numbers are never
  tested (outside the stated domain, and the example for them is inconsistent with the rule).

## Per task

| Task | Function | Reference / valid inputs / comparison |
|---|---|---|
| P015 | `string_sequence(n)` | `' '.join(map(str, range(n+1)))`. n = 0..200 plus 999, 1000, 4096. Exact `str` (no trailing space). |
| P019 | `sort_numbers(numbers)` | Single-space separated numerals `zero..nine`, sorted by numeric value, duplicates kept; returns `str`. The empty string (→ `''`) **is** tested (zero numerals is a natural degenerate input; a correct solution handles it). No leading/trailing/double spaces are tested (not specified). |
| P028 | `concatenate(strings)` | `''.join`. Includes `[]`, empty strings, spaces/newlines/unicode, a 3000-element list. |
| P035 | `max_element(l)` | Non-empty lists (empty is undefined and not tested) of ints (negative, all-negative, duplicates, 10^20, a 100 000-element list) or of floats; no mixed int/float lists (ties like `3` vs `3.0` would be ambiguous). The returned value must equal the maximum element and have its type (int → int). |
| P043 | `pairs_sum_to_zero(l)` | True iff two elements at *different positions* sum to 0. `[]` → False; a single `0` does not pair with itself (doc example). **Lists containing two or more zeros are never tested**: "two distinct elements" could mean distinct positions (`[0,0]` → True, the usual reading) or distinct values (→ False); the statement does not say. Everything else (incl. `[3,3,-3]`, `[5,-5]`) is unambiguous. Also a few lists of 1 500–2 500 elements (O(n²) solutions are fine). Must return a real `bool`. |
| P047 | `median(l)` | Non-empty lists of ints/floats, odd and even length, up to 1001 elements, unsorted, duplicates. Expected: standard median (see docstring defect). **Numeric comparison**: `int`/`float` interchangeable (`3` vs `3.0` both fine, the docstring itself mixes `3` and `15.0`), `isclose` rel/abs 1e-12; `bool`/`str` rejected. Integer division for the even case is caught (e.g. `[1,2]` → 1.5). |
| P053 | `add(x, y)` | `int`s only (the annotation): all pairs in −10..10, big ints up to 10^30, mixed signs. Exact `int` (so `float`, `str`, `bool`, 32-bit clipping fail). |
| P055 | `fib(n)` | n = 1..28 (`fib(1)=1, fib(8)=21, fib(10)=55`, so F1 = F2 = 1). **n = 0 is not tested** (1-indexed "n-th Fibonacci number" makes 0 undefined; 0-indexed gives 0). Larger n are not tested so a plain exponential recursion (a correct implementation) still finishes in ~0.1 s; floating-point (Binet) solutions are accepted as they are exact in this range. |
| P064 | `vowels_count(s)` | ASCII-letter words of length ≥ 1 (empty "word" is not tested). `a e i o u` count in both cases (`ACEDY` → 3 shows upper case counts), `y`/`Y` counts only as the **last** character. Words up to 2001 letters. |
| P075 | `is_multiply_prime(a)` | a < 100 as stated (inputs ≥ 100 are **not** tested). True iff `a` has exactly three prime factors counted **with multiplicity** (`8 = 2·2·2` → True; `1`, primes, semiprimes, `16`, `24`, `36`, `60`, `72`, `90` … → False). Tested inputs: all 22 True values < 100 + 19 hard False values (not all 99, because the very common triple-loop solution costs ~0.4 s per False input; timeout for this task is 25 s). Must return a real `bool`. |
| P077 | `iscube(a)` | Any integer: −1000..1000, `k³`, `k³±1`, `k³±k` for \|k\| ≤ 200, random cubes and their neighbours with \|k\| up to 10^5 (\|a\| up to 10^15), random integers up to 10^9 / 10^15. Reference is exact integer arithmetic. Catches `int(a**(1/3))` truncation (64), negative numbers (complex result), `% 1 == 0` tests, tolerance-based float checks at large magnitude. Must return a real `bool`. |
| P095 | `check_dict_case(dict)` | `{}` → False; any non-`str` key (int, `None`, float, tuple, `True`) → False; all keys lower case or all upper case → True; mixed → False. Only purely alphabetic keys are used for string keys (keys like `""`, `"123"`, `"a1"` are ambiguous with respect to "lower case" and are not tested). Must return a real `bool` (e.g. returning `{}` for the empty dict fails). |
| P107 | `even_odd_palindrome(n)` | The range is 1..n **inclusive** (examples). All n = 1..1000. Returns the tuple `(even_count, odd_count)`; a list fails. |
| P111 | `histogram(test)` | Space-separated lowercase letters (single spaces), `''` → `{}`; all letters tied for the maximum count are returned with that count; compared as a dict (order ignored). Multiple/leading/trailing spaces are not tested. |
| P116 | `sort_array(arr)` | Non-negative ints, `[]`, duplicates, permutations, random lists up to 1000 elements, values up to 2^40. Expected `sorted(arr, key=(popcount, value))` returned as a `list` (in-place sort returning `None` fails). See docstring defect. |
| P121 | `solution(lst)` | Non-empty int lists incl. negative numbers. Positions are 0-indexed (confirmed by the examples: `[5,8,7,1]` → 12); sum of odd elements (negative odd numbers count) at even indices. |
| P125 | `split_words(txt)` | If a space is present → words split on spaces; elif a comma is present → split on commas; else the number of lowercase `a–z` letters with odd alphabet index (`b,d,f,…`). Returns `list[str]` or `int`. Tested inputs: single-space-separated / single-comma-separated non-empty tokens (no leading, trailing or consecutive separators — behaviour there is unspecified and `split()` vs `split(' ')` vs `replace` differ), tokens may contain digits/punctuation (also commas inside space-separated text, which must stay in the words), no-separator strings with upper case/digits/punctuation, and `''` → 0. **Only the space character is used as whitespace** — tabs/newlines are not tested (the statement says "whitespace" but all examples and the usual reading use blanks; testing them would penalise `' ' in txt` solutions on an unclear point). |
| P131 | `digits(n)` | n ≥ 1 (all 1..2500, plus random up to 10^18, including numbers with many even digits and zeros). Product of the odd digits, 0 if there is none (0 is even and ignored; `105` → 5). Exact `int`. |
| P132 | `is_nested(string)` | Reference: the string contains `"[[]]"` as a **subsequence** (a valid bracket subsequence with a nested bracket exists iff `[[]]` is a subsequence; I verified this against a brute force over all subsequences for all strings up to length 12, and against all six doc examples). Tested: **every** bracket string of length 0..12 (incl. `''`), structured `[^a]^b` patterns, random strings up to length 60. Must return a real `bool`. |
| P160 | `do_algebra(operator, operand)` | Python precedence/associativity: `**` (right-assoc) before `*`/`//` (left-assoc) before `+`/`-` (left-assoc), non-negative operands, 1–6 operators; `//` is integer floor division. Cases whose evaluation would divide by zero or explode (huge powers) are generated away. Expected value computed by an own evaluator that was cross-checked against `eval` on 18 000 random expressions. Handwritten precedence traps included (`2**3**2` = 512, `100//5//2` = 10, `7//2*3` = 9, `10-3-2` = 5). `0**0` is 1 (Python semantics). Exact `int` (true division/float results fail). |

## Things I deliberately did **not** require

* Efficiency beyond sane limits (but see timeouts above: O(n²) for P043, O(cube root) loops for P077, exponential
  recursion for P055 up to n = 28, triple loop for P075 all fit).
* Non-mutation of arguments.
* Behaviour outside the stated domains (negative numbers for P116, a ≥ 100 for P075, `n = 0` for P055, empty list for
  P035/P047, empty word for P064, `[0, 0]` for P043, odd separators for P019/P111/P125, non-letter dict keys for P095).

## Self-test

`selftest/` contains: `check_refs.py` (reference implementations vs. independent brute-force oracles and the
docstring examples), `solutions.py` + `run_tests.py` (52 correct variants and 116 deliberately wrong variants over
all 20 tasks, e.g. off-by-one, wrong type, wrong precedence, plain sort for P116, docstring-hack for P047) and
`robustness.py` (hangs, syntax errors, `sys.exit`, `os._exit`, memory bombs, segfault, `input()`, printing,
`__main__` blocks, slow-but-correct solutions, bad task ids/code types). All behave as expected. The one thing I
could **not** test end-to-end is a submission that imports numpy, because numpy is not installed in the sandbox I
built this in (only the numpy-scalar conversion was tested with a stub module).
