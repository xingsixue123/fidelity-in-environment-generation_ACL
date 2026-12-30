# DECISIONS — batch_2 hidden grader

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"` (never raises). Self-tests live in `selftest/`
(`python3 selftest/run.py`, `python3 selftest/robust.py`): ~150 hand-written correct/incorrect programs plus
robustness cases (hang, memory bomb, `sys.exit`, `os._exit`, print flood, forked children, bad syntax ...); all behave as
intended.

## How a submission is graded (all tasks)

* The code is written to a temp dir and run in a fresh subprocess: `sys.executable -I -c <harness>`, own session/process
  group, stdin/stdout/stderr = /dev/null, cwd = empty temp dir, limits RLIMIT_AS 4 GiB (16 GiB if the source mentions
  numpy), RLIMIT_CPU, RLIMIT_FSIZE, recursion limit raised to 8000. The whole process group is SIGKILLed after
  **15 s wall clock** (one run executes *all* test cases of the task). Timeout, crash, `sys.exit`, `os._exit`, a missing
  output file → FAIL. The temp dir is always removed.
* The program is `exec`'d with `__name__ == "solution"` (so an `if __name__ == "__main__":` demo block is *not* run;
  top-level prints/asserts are harmless, top-level `input()` or an exception → FAIL). The function is looked up by the
  name in the statement (`string_sequence`, `sort_numbers`, ...); missing / not callable → FAIL. Arguments are passed
  **positionally** (so `check_dict_case(dict)` etc. work whatever the parameter is called) and each call gets a fresh deep
  copy of the inputs.
* The subprocess only receives inputs. Expected outputs are computed in the grader process by trusted reference
  implementations; the subprocess returns raw outputs as tagged JSON (type preserved: bool/int/float/str/list/tuple/dict/
  None; anything else, e.g. set/ndarray, is "other" and never matches; numpy scalars are converted with `.item()`).
* Any exception in any single test case → FAIL. All inputs are deterministic (seeded) and fixed; every case count is
  30–2300 so a single run takes well under a second for a reasonable solution.
* Comparison is **type-strict** unless noted: bool is not int, int is not float, list is not tuple, a returned `None` is
  wrong (functions that only mutate / print are wrong). Subclasses of int/str/dict (e.g. `Counter`) are accepted as their
  base type.
* A missing import used only in annotations (e.g. `List[str]` without `from typing import List`) raises NameError at
  definition time in Python 3.12 → FAIL (the submission must be a runnable program; the stub itself contains the import).
* Efficiency is not part of the spec; inputs are kept small enough that naive-but-correct algorithms (naive recursive
  fib, linear cube-root search, O(n²) pair search ...) finish in well under the limit.

## Per-task decisions

**P015 string_sequence** — n = 0..40 plus 50..200 (≤200 so that a recursive solution is not killed by recursion depth).
Exact string equality (`'0'` for n=0, no trailing space).

**P019 sort_numbers** — single-space separated numerals, 0–12 words, duplicates allowed, all permutations of the ten
words, **empty string → `''` is tested** (an empty list of numerals is the natural degenerate input and every straightforward
solution handles it). No leading/trailing/double spaces are tested (not allowed by "space-delimited"). Result must be `str`.

**P028 concatenate** — lists of 0–15 strings (empty strings, spaces, punctuation). Result `str`.

**P035 max_element** — non-empty lists (never `[]`); ints (positive, negative, all-negative, large) and some float lists.
Returned value must be the element itself (same type and value).

**P043 pairs_sum_to_zero** — "two distinct elements" is read as two elements at *different positions*, so `[0, 0]` →
True, `[0]` → False, `[1, 3, 5, 0]` → False (this is also the behaviour of the original reference). Lists of 0–40
ints, including `[]` (False) and duplicates. Result must be `bool`.

**P047 median** — non-empty lists of ints (and a few of floats). Standard median: middle element for odd length, mean of
the two middle elements for even length. **The docstring example `median([-10, 4, 6, 1000, 10, 20]) == 15.0` is wrong**
(sorted: -10,4,6,10,20,1000 → median is (6+10)/2 = **8.0**; 15.0 is the mean of the *wrong* pair 10, 20 — an off-by-one in
the docstring that no consistent rule reproduces). The prose ("Return median of elements") wins: the grader expects 8.0 there,
so a submission that bends its output to 15.0 fails. Comparison is numeric (int or float accepted, not bool,
rel/abs tol 1e-9) because the examples themselves show `3` for odd and `15.0` for even length.

**P053 add** — ints (negative, zero, up to 1e18). Result must be an `int` equal to x+y (a float result is rejected).

**P055 fib** — n = 1..30 (fib(1)=1, fib(2)=1, fib(10)=55). **n = 0 is not tested** (statement gives no value; 0-indexed
and 1-indexed readings differ there). n ≤ 30 so naive exponential recursion passes. Consequence (accepted): a closed-form
Binet+round solution is also accepted since it is exact in this range. Result must be `int`.

**P064 vowels_count** — non-empty ASCII alphabetic words, mixed case. 'a','e','i','o','u' count in either case; 'y'/'Y'
counts only as the last character (so `"yy"` → 1, `"y"` → 1, `"rhythm"` → 0). **Empty string, spaces, digits,
punctuation and non-ASCII letters (é, ë ...) are not tested** — the statement says "a word", and does not define the
count for non-ASCII or non-letters.

**P075 is_multiply_prime** — a = 1..99 only (the statement promises a < 100; the original suite's values ≥ 100 are
outside the stated domain). "Product of 3 primes" allows repeated primes (8 = 2·2·2 → True, 12 → True, 18 → True), i.e.
exactly three prime factors counted with multiplicity (1 → False, 2·3·5·… with 4+ factors, e.g. 16, 24, 81 → False).
Result must be `bool`.

**P077 iscube** — all integers −300..300, cubes k³, k³±1 and 2k³ for |k| ≤ 80, random cubes/neighbours up to |k| ≤ 10⁴,
random ints up to 1e9, and a few values around ±10¹⁵ (including 10¹⁵ ± 1). Negative cubes and 0 are True. A floating
cube-root solution that is exact is fine (`round(abs(a)**(1/3))**3 == abs(a)` passes); solutions with a *tolerance* test
(`abs(x-round(x)) < 1e-9`, `math.isclose`) or truncation (`int(a**(1/3))`, fails on 64) are wrong for some stated-valid
integers and FAIL. (This is the most "strict" decision of the batch: the tolerance tests fail from roughly 3·10⁸ up.)
Result must be `bool`.

**P095 check_dict_case** — dict keys are strings made only of ASCII letters (so every key is *unambiguously* lower or
upper or mixed case; keys such as `""`, `"123"`, `"_"` which have no cased letters are not tested), or non-string keys
(int, None, float, tuple, bool). True iff the dict is non-empty, all keys are `str`, and (all lower or all upper). Empty dict
→ False; any non-string key → False; capitalised keys ("Name") → False. Result must be `bool`.

**P107 even_odd_palindrome** — every n in 1..1000. Palindromes in 1..n inclusive; result is a **tuple** `(even, odd)`
of ints (a list is rejected; the statement says tuple).

**P111 histogram** — strings of single lowercase letters separated by single spaces (0–14 letters, alphabets of size 1–26).
`''` → `{}`. Returns all letters tied for the max count. Result must be a `dict` (insertion order irrelevant).

**P116 sort_array** — rule used: sort by number of 1-bits of the binary representation ascending, ties by value
ascending, domain **non-negative integers** (0, 1, duplicates, up to 1e9, and `[]`), result a new `list`.
**The docstring examples contradict the prose**: `[1,5,2,3,4]` is shown as `[1,2,3,4,5]` and `[1,0,2,3,4]` as `[0,1,2,3,4]`
(by the stated rule these are `[1,2,4,3,5]` and `[0,1,2,4,3]`: 4 has one 1-bit, 3 has two) and the negative example is a
plain sort. All examples equal plain `sorted()`. I follow the explicit prose rule (which is also what the original
benchmark's tests check), so a program that merely sorts numerically FAILS. **Negative numbers are not tested at all**
(outside the stated domain, and the negative example is inconsistent with any 1-bit rule), so either handling of
negatives is accepted.

**P121 solution** — non-empty lists of ints (negatives allowed) of length 1–30; positions are 0-based (as in the examples);
sum of odd values at even indices. Result `int`.

**P125 split_words** — priority exactly as in the statement: if the text contains a space → split on spaces (commas stay
inside the words); else if it contains a comma → split on commas; else → count of characters in 'a'..'z' whose index
(a=0) is odd (b,d,f,... — `"abcdef"` → 3; upper-case letters, digits, punctuation are not counted). Tested inputs only
use the ASCII space as whitespace, and **never contain leading/trailing/consecutive separators or empty tokens** (it is
ambiguous whether `"a  b"` or `"a,,b"` yields empty strings), no tabs/newlines, no non-ASCII. `''` → 0 is tested.
Result: `list` of `str`, or `int`.

**P131 digits** — positive ints: 1..399, random up to 18 digits, all-even numbers (→ 0), numbers whose odd digits are
mixed with zeros (zeros are even and must be ignored, e.g. 105 → 5). Result `int`. 0 and negatives are not tested.

**P132 is_nested** — semantics: True iff some subsequence of the string is a balanced bracket sequence with nesting, which
is equivalent to "`[[]]` occurs as a subsequence". Verified by brute force over all strings of length ≤ 12 and against the
original reference algorithm for all strings of length ≤ 15. Inputs: every string of length 1..10 (2046 strings), 150 random
strings of length 11–50, assorted fixed/patterned strings, and `''`. Result must be `bool`.

**P160 do_algebra** — expression is built left to right and evaluated with normal Python/mathematical precedence
(`**` > `*`, `//` > `+`, `-`; `**` right-associative; `*`/`//`/`+`/`-` left-associative), i.e. what `eval` of the joined string
gives. 2–7 operands, operators drawn from the five allowed, all operator pairs on many operand triples, plus the docstring
example. Operands are non-negative ints (mostly 0..9, some up to 1000). Cases with division by zero, `0**0`, or very large
intermediate values (> 200 bits) are discarded. Result must be `int`.

## Known judgement calls (where a different grader might disagree)

* P047 and P116: docstring examples are inconsistent with the prose; prose/standard definition followed (see above).
* P043: `[0,0]` counts as a pair summing to zero.
* P055: n ≤ 30 only, n = 0 not tested; P075: only a < 100; P019: `''` tested.
* P077: large-magnitude integers are tested, so tolerance-based float cube-root checks fail.
* Python 3.12 is the target; the grader itself uses only the standard library (verified locally on 3.10, no 3.12-only or
  3.10-incompatible features are used).
