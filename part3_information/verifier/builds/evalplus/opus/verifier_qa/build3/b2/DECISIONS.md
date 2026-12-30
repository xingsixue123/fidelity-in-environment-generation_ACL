# Grader decisions

Deliverable: `verifier.py` (`verify(task_id, code) -> "PASS" | "FAIL"`). It reads `tests.json` (hidden inputs
and expected outputs) and `verifier_runner.py` (the child-side harness), both next to it.
`dev/build_tests.py` regenerates `tests.json` deterministically; `dev/selftest.py` runs 135 hand-written
programs (correct, wrong, slow and hostile) through `verify` and checks the verdicts.

The task owner's answers (Q1–Q24) were followed exactly; they are cited below as "owner".

## How a submission is run

* **Code runs exactly as submitted** (owner Q12). The grader adds no imports and does not strip markdown
  fences. So `List[...]` without `from typing import List` (NameError while defining the function) and
  fenced code (SyntaxError) FAIL.
* Each `verify` call starts one fresh interpreter (`sys.executable -c <runner> <config>`). The working
  directory is an empty temp dir, stdin is `/dev/null`, stdout and stderr are discarded, and the process
  runs in its own session (the whole process group is SIGKILLed at the end). `PYTHONHASHSEED=0` and BLAS
  thread counts are set to 1. Limits are 4 GiB address space, no core files, and 64 MiB file size.
* The program runs as a module named `submission` (not `__main__`), so code under
  `if __name__ == "__main__":` does not run. Unguarded top-level code does run; if it raises (for
  example `input()` hitting EOF, or `sys.exit()`), the submission FAILs.
* The task's function must exist under the name in the statement (helpers, imports and extra code are
  fine). It is called positionally once per hidden input, on a fresh copy of the arguments.
* **Verdict.** PASS only if every input returns a value equal to the expected one within the time limit.
  A raised exception (including `SystemExit`), a crash, an early exit, a wrong value, a missing
  function, a syntax error or a timeout is a FAIL. The grader stops at the first failure.

## Comparing outputs

Outputs are compared with plain Python `==` (owner Q3), with these details:

* Values that are `==`-equal pass even when the type differs. 1/0 pass for True/False, 55.0 passes for
  55, and numpy scalars (`np.int64`, `np.float64`, `np.bool_`) pass. So do `Counter`, `OrderedDict` and
  `defaultdict` for a dict, a namedtuple for a tuple, and `Fraction`/`Decimal` numbers.
* A list never equals a tuple, so a list for `even_odd_palindrome` FAILs (owner Q3), and so does a tuple
  where a list is expected. A numpy array is never accepted (its `==` is element-wise, not a bool).
  Neither are generators, sets where a list is expected, `None`, and so on.
* **Float tolerance.** Where the expected value is a float, an absolute difference of up to 1e-6 also
  passes (owner Q3). Integer and other expected values need exact `==`.
* **Results become plain data before comparison.** The child converts each result to plain data
  (int, float, bool, str, list, tuple, dict, set, None, Fraction) and sends it to the grader process
  over a private pipe, and the grader process compares. A class with an always-true `__eq__`, or a
  subclass of int/list/dict/str that overrides `__eq__`, is therefore judged by its real contents.
  Stray prints, including printed fake protocol lines, cannot affect the verdict.
* Strings longer than 10,000 characters (only `string_sequence` for large n) are compared by length and
  SHA-256.

## Time limits

* **Per input:** 4 s. The owner's rule is max(4 s, 4 x the reference's time); every reference solution
  takes well under 1 s per input (the slowest, `string_sequence(1000000)`, takes about 0.1 s), so the
  limit is 4 s for every task. The grader process kills the child if no result arrives within 6 s
  (4 s plus 2 s grace for reporting the result).
* **Load:** starting the interpreter and running the program's top-level code may take up to 10 s.
* **Total:** 26 s for the whole run. This keeps one `verify` call under about 30 s, as the README
  requires. Test sets are sized so that a correct solution needs about 0.01–0.3 s in total; the
  slowest valid solutions I tried were well inside the cap: the canonical triple-loop
  `is_multiply_prime` (about 1.3 s) and a cubic all-substrings `is_nested` (about 6.5 s, 0.5 s per
  input at most).
* Inputs that only slow solutions struggle with come first in a task's test list (largest `fib` n,
  largest `iscube` values, longest `is_nested` strings, `string_sequence(1000000)`). Exponential or
  linear-scan solutions therefore fail on the first input, after about 6 s.

## Per-task decisions

Each task lists its number of hidden inputs, the input domain, the expected-output rule, and the
solutions known to FAIL.

### P015 `string_sequence` (85 inputs)
n ranges from 0 to 1,000,000 (owner Q21): all n in 0..40, 30 random n below 1000, 11 n between 1000
and 250,000, and 1,000,000, 999,999, 765,432 and 500,001. No negative n. The expected value is
`' '.join(str(i) for i in range(n+1))`, so `string_sequence(0) == '0'`. Off-by-one, a trailing space,
recursion (RecursionError) and quadratic string building (timeout at 1e6) FAIL.

### P019 `sort_numbers` (142 inputs)
Words come from `zero`..`nine`, separated by single spaces with no leading or trailing spaces. Repeated
words are common and every copy must be kept, in sorted order. `''` is tested and must return `''`
(owner Q14). Solutions that do `numbers.split(' ')` without filtering crash on `''` and FAIL; so do
solutions that deduplicate or sort alphabetically.

### P028 `concatenate` (104 inputs)
Lists of 0 to 60 strings, including `[]` (expected `''`), empty strings, spaces, punctuation and a few
non-ASCII characters. The expected value is `''.join(strings)`.

### P035 `max_element` (430 inputs)
Non-empty lists only (owner Q22) of length 1 to 1000: 170 int lists (many all-negative, values up to
1e12 in magnitude), 235 all-float lists and 16 mixed int/float lists. No strings. The expected value
is `max(l)`, and float expectations get the 1e-6 tolerance. Initialising the running maximum to 0
FAILs on the all-negative lists.

### P043 `pairs_sum_to_zero` (280 inputs)
Int lists of length 0 to 500. "Distinct" means different positions (owner Q5): `[0, 0]` and any list
holding two zeros returns True, while a single 0 never pairs with itself (`[1, 3, 5, 0]` returns
False). `[]` is tested and returns False. About 35% of the inputs are True.

### P047 `median` (360 inputs)
Non-empty lists of length 1 to 1000: about 190 int lists (|x| ≤ 1e6), 156 float lists and 10 mixed
lists (owner Q15). For odd length the expected value is the middle element of the sorted list; for even
length it is `(a + b) / 2`, the true mean, so flooring FAILs. Result type doesn't matter as long as
`==` holds, so 3.0 for 3 and `numpy.median` / `statistics.median` all pass. Float expectations get the
1e-6 tolerance.

The docstring's second example is wrong: the true median of `[-10, 4, 6, 1000, 10, 20]` is 8.0, not
15.0, and the test expects 8.0.

### P053 `add` (198 inputs)
Ints only, plus bools such as `add(True, True) == 2` and `add(False, 5) == 5` (owner Q23). Values range
from small to about ±1e29 and the sum must be exact, so float or int64 arithmetic FAILs.

### P055 `fib` (89 inputs)
Every n from 86 down to 0 (descending, so exponential recursion times out on the first input), plus
`False` (expected 0) and `True` (expected 1) (owner Q6, Q16). Results are exact ints, with
`fib(86) = 420196140727489673`. Naive recursion FAILs the time limit, the float Binet formula FAILs
from n ≈ 71, and `fib(0) == 1` variants FAIL.

### P064 `vowels_count` (212 inputs)
`''` is tested and must return 0 (owner Q17); the canonical `s[-1]` solution crashes on it and FAILs.
Every other input is 1 to 30 ASCII letters in mixed case, many ending in y or Y. The expected value
counts `aeiou` in either case, plus 1 when the last character is `y`/`Y`. No non-letters and no
non-ASCII characters.

### P075 `is_multiply_prime` (131 inputs)
Every a in 1..99 plus 32 values in [-102, 0], including 0 (owner Q18). Nothing at or above 100 is
tested. The expected value is True iff a ≥ 2 has exactly three prime factors counted with multiplicity
(owner Q7): 8, 12, 18, 20, 27, 28, 30, 42, 44, 45, 50, 52, 63, 66, 68, 70, 75, 76, 78, 92, 98 and 99.
All values ≤ 1 return False. Requiring distinct primes FAILs, as do crashing on negatives and looping
forever on 0.

### P077 `iscube` (374 inputs)
Values have up to 26 digits (|a| < 1e26, owner Q8) and 143 are negative. They are exact cubes of
random k up to 464,158,883, near-cubes (k³ ± 1, ± 2, ± k, + 3k²), random large values, and small
values. The expected value is the exact answer, and negative cubes return True. Rounding the float cube
root of |a| and checking exactly passes. FAIL: linear scans (timeout), `a ** (1/3)` on negatives
(complex result), truncating with `int()`, and `math.isclose` checks (near-cubes).

### P095 `check_dict_case` (195 inputs)
All keys are strings (owner Q9). The docstring's example with the int key 8 is therefore not tested,
per the owner's answer. Keys are classified with `str.islower()` / `str.isupper()`:

* A key with no cased letter (`'1'`, `'2019'`, `'8'`, `''`, `'_'`) is neither, so the dict returns
  False.
* Keys that mix letters with digits or symbols are judged by their letters (`'first_name'` and
  `'or$50,00ange'` are lower case).
* An empty dict returns False.

Dicts hold 1 to 7 keys, often with one odd key placed anywhere, so the canonical solution, which stops
checking after the second key, FAILs.

### P107 `even_odd_palindrome` (204 inputs)
n in 1..1000 (statement): all n in 1..60, boundary values around 99/100/101, 111, 121, 191, 202, 505,
898–1000, and random n. The expected value is the tuple `(even_count, odd_count)` over 1..n inclusive.
A list FAILs (owner Q3); a namedtuple or numpy ints pass.

### P111 `histogram` (205 inputs)
Single lowercase letters separated by 1 to 4 spaces. 191 inputs contain double spaces and 141 have
leading or trailing spaces (owner Q24). `''` is tested and returns `{}`; strings of only spaces are not
tested. Empty tokens are ignored. The expected value is a dict of every letter tied for the top count.
The canonical `split(" ")` solution, which can add a `''` key, FAILs. Returning a `Counter` passes.

### P116 `sort_array` (159 inputs)
The stated rule wins over the contradictory examples (owner Q1): sort by the number of 1-bits, then
by value, so `[1, 5, 2, 3, 4] -> [1, 2, 4, 3, 5]`. Inputs are non-negative int lists of length 0 to
100, values up to 2⁴⁰, including `[]`. The only negative input is `[-2, -3, -4, -5, -6]`, which must
return `[-4, -2, -6, -5, -3]` (owner Q10): 1-bits of the absolute value, ties by signed value. Plain
ascending sort, two's-complement counting and a missing value tie-break all FAIL.

### P121 `solution` (200 inputs)
Non-empty int lists of length 1 to 100, including negatives (Python `%`, so -3 is odd). The expected
value is the sum of odd elements at even 0-based indices.

### P125 `split_words` (235 inputs)
The expected value depends on the input:
* **Any whitespace present:** return `txt.split()` (owner Q11). These inputs have repeated, leading and
  trailing spaces. 66 contain newlines, and 6 contain only newlines as whitespace, where the newline
  must still act as a separator. No tabs or carriage returns.
* **Otherwise, a comma present:** return `txt.split(',')`. No comma input has empty pieces (owner Q19).
* **Otherwise:** return the count of lowercase a–z letters with an odd alphabet index. `''` returns 0.

All inputs are ASCII, so `islower()` and `'a' <= c <= 'z'` agree. A solution that only checks for `' '`
(the canonical) FAILs on the newline-only inputs, and so does `split(' ')`.

### P131 `digits` (183 inputs)
Positive ints only, from 1 up to about 1e30, including many all-even-digit numbers (expected 0). The
expected value is the product of the odd digits, or 0 if there are none.

### P132 `is_nested` (290 inputs)
The contiguous reading applies (owner Q2): True iff some contiguous substring is a balanced bracket
sequence with nesting depth ≥ 2. Equivalently, in greedy stack matching some matched pair is not
adjacent.

Inputs: 140 True and 150 False. They range from `''` (expected False) to 469 characters, with 29 over
300 and the longest first (owner Q20). They include long all-False strings of the form
`(']' | '[]')* ('[' | '[]')*`, the same strings with one `[[]]` inserted, `'[]' * 234`, and cases like
`'[][][]'` and `'[[][]['` that only the subsequence reading would call True.

Results: the canonical subsequence solution FAILs; subsequence enumeration FAILs on correctness or
time; linear, quadratic and cubic contiguous solutions PASS. Expected values are cross-checked against
an independent quadratic scan, and against brute force over all substrings for every input of at most
18 characters.

### P160 `do_algebra` (170 inputs)
1 to 8 operators from `+ - * // **` and non-negative operands. The expected value is the expression
evaluated with Python precedence and associativity, so `**` is right-associative (`2 ** 3 ** 2 = 512`).
Inputs that divide by zero or produce more than 40 digits are excluded. Left-to-right evaluation,
left-associative `**` and true division all FAIL.

## Adversarial submissions (owner Q13 left this open)

The grader resists accidental and low-effort cheating:
* custom `__eq__` objects and subclasses (results are converted to plain data in the child);
* printed or forged output (results travel on a private pipe; stdout and stderr are discarded);
* monkey-patching of builtins after load (the runner keeps its own references, taken before the
  program runs);
* `sys.exit`, `os._exit` and closing stdout;
* infinite loops that swallow exceptions (the grader process enforces the timeout);
* memory bombs and leftover child processes or threads.

Expected outputs are never sent to the child process. It is **not** a sandbox: a deliberately malicious
program could inspect the runner's memory, write forged records to the pipe, or read `tests.json` from
disk. Defending against that would need OS-level isolation, which is out of scope here.
