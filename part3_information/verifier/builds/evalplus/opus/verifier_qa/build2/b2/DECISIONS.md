# Grader decisions

Deliverable: `verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. `selftest.py` holds
123 hand-written submissions (correct ones, typical wrong ones and harness-abuse cases) with the
verdict each should get. Run it with `python selftest.py [TASK_ID ...]`. All 123 currently get the
expected verdict.

## Global decisions (all tasks)

**Running the submission**
* No preprocessing (owner, Q12). The code runs exactly as submitted, so markdown fences fail as a
  SyntaxError, and using `List` without importing it fails with a NameError when the annotation is
  evaluated. A file with `from __future__ import annotations` is not affected and passes.
* The code is executed in a fresh subprocess (`sys.executable -B [-P]`) as the module `solution`,
  not `__main__`. Code under `if __name__ == "__main__":` therefore does not run, and a function
  defined only inside that block counts as missing. The entry point must be a callable
  module-level name; it is called positionally, once per test.
* Each call gets a fresh copy of its arguments, because they are decoded from JSON for every call.
  Mutating an input therefore cannot affect later tests or the expected values.
* The submission's stdin, stdout and stderr are `/dev/null`, so prints are ignored and reading
  input fails.
* Module-level code gets 10 s.
* Child environment:
  * Fixed `PYTHONHASHSEED=0`, so verdicts are reproducible.
  * BLAS thread variables set to 1.
  * Address-space limit of 4 GiB.
  * Runs in its own process group, which is SIGKILLed at the end. Threads or grandchildren left
    behind do not matter.
* A light reliability guard runs before the submission is loaded, in the style of
  human-eval/EvalPlus. It sets `exit`/`quit` to None, along with the `os` functions for killing,
  spawning, forking, exec, deletion, renaming and permission changes, `shutil.rmtree/move/chown`
  and `subprocess.Popen`. Calling any of them raises, which means FAIL. Imports are not
  restricted.

**Time limits**
* Each test has a time limit of 4 s (owner: max(4 s, 4 × reference time); every reference here
  takes milliseconds). It is enforced in two ways: SIGALRM interrupts the call, and the measured
  wall time is checked after it returns, so a submission that swallows the alarm still fails.
* The whole subprocess is capped at 25 s of wall time, which keeps `verify` under about 30 s. The
  test sets are sized so that correct solutions take 0.1–1.5 s, and reasonably slow but correct
  ones (for example the cubic `is_nested` scan, about 9 s) also fit.
* Tests that need a fast algorithm come first (`fib(86)`, 26-digit `iscube`, 469-character
  `is_nested`, `string_sequence(10**6)`). Exponential or linear-scan solutions therefore fail after
  one 4 s timeout.
* The child stops at the first exception or timeout.

**Comparing outputs** (owner, Q3)
* Comparison uses plain Python `==` against the reference value.
  * 1/0 for True/False passes, as do 55.0 for 55, numpy scalars (converted with `.item()`), a
    Counter, defaultdict, OrderedDict or UserDict for a dict, an int subclass for an int, and
    Fraction or Decimal values that are `==`-equal.
  * A list never equals a tuple, so `[e, o]` for P107 fails, and so does a tuple for P125.
* When the expected value is a float, the result also passes if `|out - exp| <= 1e-6 + 1e-7*|exp|`.
  This is the owner's absolute tolerance of 1e-6 plus the relative term of numpy's `allclose`, so
  numerically equivalent formulas such as `a/2 + b/2` are not failed over one unit in the last
  place on large floats.
* Results travel back through a strict whitelist serializer. It accepts
  None/bool/int/float/str/list/tuple/dict, their subclasses (reduced to the builtin base value,
  ignoring overridden methods), complex, Fraction, Decimal, User* containers, numpy scalars and
  0-d arrays.
  * Anything else fails: arbitrary objects with a custom `__eq__`, generators, sets, multi-element
    numpy arrays.
  * An object whose `__eq__` always returns True cannot pass.

**Adversarial submissions** (Q13, my judgment). The grader blocks accidental routes and the easy
deliberate ones:
* Expected outputs never enter the child process, and there is no test data file on disk. Tests
  are generated deterministically inside `verifier.py`, and the references run in the grader's
  own process.
* Results are written to a private, non-inheritable pipe. Each record is tagged with a random
  per-run nonce that only the harness sees (it arrives on stdin, which is then closed). Forged
  stdout lines go to `/dev/null`. Any malformed or out-of-order record on the channel is a FAIL,
  never a PASS.
* The parent only parses JSON with type tags. It never uses pickle or eval on child output.

A submission that deliberately inspects the harness's frames or memory inside its own process
could still forge results. That would need an OS-level sandbox, which is out of scope here.

**Inputs.** Only inputs the statement allows are used, as narrowed by the owner's answers. Each
task's tests combine:
* the statement and docstring examples, with corrected expectations where the statement is wrong
  (P047, P116);
* the owner's explicit cases;
* hand-picked edge cases;
* seeded random inputs (`random.Random("hidden-grader:<id>:v1")`), deduplicated.

## Per-task decisions

| Task | Entry point | Valid inputs used / expected behaviour | Tests |
|---|---|---|---|
| P015 | `string_sequence` | `n` from 0 to 10^6 (`n=0` gives `'0'`); never negative (Q21). Includes 10^6, 999999, 543210, 100000 and 65536. A quadratic string build or recursion fails. | 161 |
| P019 | `sort_numbers` | Words separated by single spaces with no leading or trailing spaces. `''` must give `''` (`split(' ')` with a dict lookup crashes, so it fails). Repeated words must all be kept, so set-based answers fail (Q14). Inputs range from 1 word to 50 words with many repeats. | 160 |
| P028 | `concatenate` | Lists of 0–2000 strings, including `''`, spaces, newlines, tabs and non-ASCII text or emoji. Must equal `''.join`. | 141 |
| P035 | `max_element` | Non-empty lists only (Q22): 105 all-float lists (25 of them all-negative), mixed int/float, all-negative int lists, big ints, and lists of 5000 elements. The result must `==` the maximum, so initialising with 0 fails. | 236 |
| P043 | `pairs_sum_to_zero` | "Distinct" means different positions (Q5): `[0,0]` and other lists with two zeros give True, a single 0 does not pair with itself, and `[]` gives False. Lists are built to give a mix of True and False results. Values reach up to ±10^6 and sizes go up to about 300, so O(n²) solutions are fine. | 252 |
| P047 | `median` | Non-empty int and float lists (about 100 random all-float lists) of odd and even length; most even-length int lists have a middle sum that is odd, so floor division fails. Even length uses the true mean of the two middle elements (the docstring's `15.0` is wrong; the expected value is `8.0`). The result type is free (`3.0` for 3, `8` for 8.0); floats get the tolerance (Q15). | 277 |
| P053 | `add` | Ints only, up to about ±10^29 and computed exactly (`float(x)+float(y)` fails), plus the four bool pairs (`add(True,True)==2`) (Q23). | 148 |
| P055 | `fib` | `n` from 86 down to 0, plus `False` and `True`, which must give 0 and 1 (Q6, Q16). `fib(0)=0` and `fib(86)=420196140727489673`. Naive recursion times out, and Binet's formula with floats is wrong from about n = 71. | 89 |
| P064 | `vowels_count` | `''` gives 0. All other inputs are plain ASCII letters in either case, many ending in y or Y, some with y inside the word, and one 10001-character string (Q17). Indexing `s[-1]` without a guard crashes on `''`. | 209 |
| P075 | `is_multiply_prime` | Every `a` in 0..99 plus 29 negatives down to -102; nothing at or above 100 (Q18). True means exactly 3 prime factors counted with multiplicity (8, 12, 18, 20, 27, … 98, 99) (Q7). 0 and negatives give False, so factor loops that hang on 0 or use `abs` fail. The original triple loop with `is_prime` passes in about 2 s. | 129 |
| P077 | `iscube` | Exact answer for \|a\| ≤ about 1.0e26 (Q8). Includes 26-digit cubes and near-cubes (k³±1, ±2, ±3k), random 7–26-digit ints, everything in −30..30, ±k³ and ±(k³±1) for k < 60, and 152 negative values. Rounding `abs(a)**(1/3)` passes. `a**(1/3)` on a negative number (complex result), `int()` without rounding, tolerance-based checks and linear scans fail. | 451 |
| P095 | `check_dict_case` | String keys only (Q9; the int key in the statement becomes the string `'8'`, as in the owner's `'5'` example). Uses Python's `islower()`/`isupper()`: keys with no cased letter (`'1'`, `'2019'`, `''`, `' '`, `'_'`) are neither, so the dict gives False. `first_name` and `or$50,00ange` count as lower case. All keys are checked, with the violating key placed at random positions including the 3rd and later, so a check of only the first two keys fails. `{}` gives False. | 206 |
| P107 | `even_odd_palindrome` | Every `n` from 1 to 1000. The result must be a tuple `(even, odd)`; a list fails (Q3). | 1000 |
| P111 | `histogram` | Space-separated single lowercase letters, mostly with runs of 1–4 spaces and often leading or trailing spaces. Empty tokens are ignored, `''` gives `{}`, and inputs made only of spaces are not used (Q24). All letters tied for the maximum are returned. | 217 |
| P116 | `sort_array` | Sort by the number of 1-bits, then by value (Q1). Non-negative lists up to 2^64, including `[]`, and many popcount ties. The only negative input is `[-2,-3,-4,-5,-6]`, expected `[-4,-2,-6,-5,-3]`: 1-bits of the absolute value, ties by signed value (Q10). An `x &= x-1` loop never ends on negatives, so it times out. | 176 |
| P121 | `solution` | Non-empty int lists, including negatives (−3 is odd) and a 5000-element list. Sum of odd elements at even (0-based) indices. | 196 |
| P125 | `split_words` | Behaves like `str.split()` (Q11). Whitespace inputs have repeated, leading and trailing spaces; some also contain newlines as separators, and every one contains at least one space. Comma inputs have no whitespace and no empty pieces (Q19). Counting inputs have no whitespace or commas and mix upper/lower case, digits and punctuation; they count lowercase letters at odd alphabet index (b, d, …, z). `''` gives 0. See note 1. | 282 |
| P131 | `digits` | Positive ints: every value from 1 to 200, plus random values up to 10^40, all-even-digit numbers (giving 0), all-odd-digit numbers, and mostly-even numbers containing a single 1 (giving 1). | 354 |
| P132 | `is_nested` | Contiguous reading (Q2): True if some contiguous substring is balanced with depth ≥ 2. That is the same as greedy bracket matching containing a non-adjacent pair, and as the string not matching `(]\|[])*([\|[])*`. The oracle was cross-checked against brute force on every string up to length 12. Tests: all strings up to length 8, the statement and owner examples (`'[][][]'` and `'[[][]['` give False), 180 strings of 9–299 characters and 64 strings of 300–469 characters, which include many False strings that the subsequence reading would call True (Q20). Enumerating subsequences times out. See note 2. | 757 |
| P160 | `do_algebra` | Evaluated with Python precedence: `**` is right-associative and binds tighter than `*` and `//`, which bind tighter than `+` and `-`. Operands are non-negative ints up to 10^4 and there are 1–10 operators. Inputs where the reference would divide by zero or build a huge power are excluded, so results stay at most 123 digits. Evaluating left to right, or treating `**` as left-associative, fails. | 230 |

### Notes

1. **P125, newlines without spaces.** The owner describes the tested inputs as containing spaces,
   "some also contain newlines". The grader therefore uses newlines only together with spaces. A
   solution that checks `' ' in txt` and then calls `txt.split()`, like the original canonical
   solution, passes. One that splits with `split(' ')` or `re.split(r'\s+')` fails because of the
   newlines and the leading or trailing spaces.
2. **P132, slow but correct solutions.** A slow but correct O(n³) scan passes: its worst input
   takes about 0.9 s, which is under the 4 s limit.
