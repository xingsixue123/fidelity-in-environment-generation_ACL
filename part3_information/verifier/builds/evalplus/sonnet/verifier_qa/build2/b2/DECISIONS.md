# DECISIONS

Deliverable: `verifier.py` (single self-contained file, stdlib only, no data files) exposing
`verify(task_id, code) -> "PASS" | "FAIL"`. Everything below is how the grader decides.
Where the task owner answered a question, the answer is applied as given (marked **[owner Qn]**).

## 1. Mechanics (all tasks)

* **Isolation.** Each `verify` call starts one child process (`sys.executable -B -c <harness>`) in a fresh
  empty temp directory, in its own session/process group (killed with `SIGKILL` at the end, so stray
  background processes die too). The submission is never executed in the grader's process.
  Child limits: address space 4 GiB, CPU 60 s, file size 64 MiB, no core dumps; BLAS/OpenMP threads = 1.
* **Environment of the child.** Parent environment minus all `PYTHON*` variables except path-related ones;
  the interpreter's own library paths (site-packages etc.) and the original `PYTHONPATH` are forwarded so
  that `import numpy` works however it is provisioned. The directory containing `verifier.py` is never
  forwarded (a submission cannot `import verifier`). `-I` was deliberately *not* used for that reason.
* **Protocol.** The child gets only *inputs*, one case at a time, over private pipe fds; fd 0/1/2 are pointed
  at `/dev/null` before the submission is executed, so `print`, `input()`, stderr noise and raw
  `os.write(1, ...)` are harmless. The expected outputs exist only in the parent.
* **Run exactly as submitted [owner Q12].** No fence stripping, no import injection. A missing `List` import
  (NameError on the annotation), markdown fences (SyntaxError), syntax errors, a missing/uncallable function,
  an exception at import or at call time, `sys.exit`, a crash or a killed child are all FAIL.
  The code is exec'd with `__name__ == "submission"`, so an `if __name__ == "__main__":` demo block does not run.
* **Return-value handling [owner Q3].** The child converts the return value into a tagged JSON structure by an
  exact type whitelist: bool/int/float (and `numbers.Integral`/`numbers.Real` such as `numpy.int64`/`float32`,
  `numpy.bool_`) -> number; `str`; `list`; `tuple`; `dict`/`Mapping` (Counter, defaultdict, OrderedDict...).
  Anything else (None, generators, ndarray, sets, objects with a custom `__eq__`, ...) becomes an "unknown"
  marker and FAILs. Subclasses are unwrapped through the base-class methods, so an overridden `__eq__`,
  `__iter__` or `__str__` cannot influence the verdict.
  The parent then compares with plain `==` semantics: `1 == True == 1.0`, `55.0 == 55`, Counter == dict,
  but **list != tuple** (so a list for `even_odd_palindrome` FAILs) and tuple != list (`sort_array` returning a tuple FAILs).
  Where the *expected* value is a float, an absolute difference of up to 1e-6 is accepted as well [owner Q3, Q15].
  NaN/inf never equal anything. Results that cannot be serialised (e.g. > 4300-digit ints) FAIL.
* **Time limits [owner Q4].** Every input has a hard wall-clock limit of `max(4 s, 4 x reference time)`
  (the reference is measured per input in the parent; in practice 4 s). On expiry the child is killed -> FAIL.
  Loading the submission may take up to 10 s; the whole call is capped at 24 s (-> FAIL), so a call never
  exceeds ~30 s. Correct solutions finish a call in 0.02-0.5 s.
* **Fail fast.** The first wrong answer / exception / timeout ends the run with FAIL. Heavy inputs are
  ordered first so that slow solutions die after one time-out (e.g. naive `fib` costs one 4 s wait).
* **Inputs** are generated deterministically inside `verifier.py` (seeded `random.Random`) from per-task
  generators; the expected values come from reference solutions in the same file, which were cross-checked
  against brute force (see `tests/check_refs.py`). Each input is a fresh deserialised copy, so
  mutation of arguments cannot leak between cases.
* **Adversarial submissions [owner Q13: left to me].** Blocked: custom `__eq__`/`__bool__` objects, stray
  prints/`input()`, writing garbage to fd 1/2, hanging, memory bombs, fork leftovers, importing the grader
  module, forged "OK" lines on stdout. Not blocked (and not realistically blockable without a separate
  OS-level sandbox): a deliberately hostile submission that scans the file system for `verifier.py`,
  reverse-engineers the private pipe fd from inside the child and writes forged replies computed from the
  reference code it found. The expected outputs are never present in the child process, so a forged reply
  would have to recompute them.

## 2. Per-task decisions

Test counts are approximate (see `tests/check_refs.py` for the exact audit). "Valid input" means
what the generators produce.

| Task | Function | Expected behaviour / reference | Valid inputs tested | Notes |
|---|---|---|---|---|
| P015 | `string_sequence(n)` | `' '.join(map(str, range(n+1)))` | n = 0..60, random up to 3000, 4000, 30 000, 250 000 and 1 000 000; never negative [owner Q21] | `string_sequence(0) == '0'`. A recursive solution fails on the deep inputs (RecursionError). Exact string equality. |
| P019 | `sort_numbers(numbers)` | words sorted by numeric value, joined by single spaces | `''` (-> `''`), single words, 1-12 words, many repeated words (duplicates kept), 100-400 word strings; single spaces only, no leading/trailing space [owner Q14] | `split(' ')` on `''` crashes -> FAIL. |
| P028 | `concatenate(strings)` | `''.join(strings)` | `[]`, `['']`, lists of 0-20 strings (ASCII, spaces, newlines, a few non-ASCII), two lists with 1000-3000 strings | `List[str]` annotation without import -> FAIL [owner Q12]. |
| P035 | `max_element(l)` | `max(l)` | non-empty lists of ints (small .. 1e18), all-negative lists, ~230 float lists, ~25 mixed int/float lists, lists of 50k-100k elements; no strings, no empty list [owner Q22] | float results accepted within 1e-6. |
| P043 | `pairs_sum_to_zero(l)` | True iff two **different positions** i != j have l[i] + l[j] == 0 | docstring cases, `[0, 0]` -> True, `[0]` -> False, `[1,3,5,0]` -> False, `[]` -> False, collision-heavy small lists, constructed True/False lists (50/50), lists up to ~600 elements, +-1e18 [owner Q5] | Sizes are chosen so that the naive O(n^2) double loop still passes comfortably. |
| P047 | `median(l)` | true median: middle element for odd length, mean of the two middle elements for even length | non-empty lists of ints (to +-1e9), floats (+-1e4), mixed; lengths 1..3001 [owner Q15] | **The docstring example `median([-10, 4, 6, 1000, 10, 20]) -> 15.0` is wrong** (true median is 8.0); the grader expects 8. Result type is irrelevant when `==` holds (3.0 for 3, 8 for 8.0); float results within 1e-6; 2.5 cannot be floored. |
| P053 | `add(x, y)` | `x + y`, exact | small ints, ints up to ~1e29 (negative too), bools (`add(True, True) == 2`); no floats [owner Q23] | int64 wrap-around / float arithmetic FAIL. |
| P055 | `fib(n)` | F(0)=0, F(1)=1, F(n)=F(n-1)+F(n-2), exact | every n in 0..86 (F(86)=420196140727489673), plus `False` -> 0 and `True` -> 1 [owner Q6, Q16] | Float Binet fails (wrong from n~71); naive recursion hits the 4 s limit; memoised/iterative pass. |
| P064 | `vowels_count(s)` | count of aeiou (either case) + 1 if the last character is `y`/`Y` | `''` -> 0, ASCII letters only (many ending in y/Y, y in the middle too), strings up to 20 000 chars [owner Q17] | |
| P075 | `is_multiply_prime(a)` | True iff a > 1 and the number of prime factors **counted with multiplicity** is exactly 3 | every integer from -102 to 99 (22 True values: 8, 12, 18, 20, 27, 28, 30, 42, ..., 98, 99); a <= 1 -> False [owner Q7, Q18] | A solution that loops forever on 0 hits the time limit -> FAIL. |
| P077 | `iscube(a)` | exact integer test "a is k**3 for an integer k" (negative cubes True, 0 True) | all a in -130..130, cubes and cube+-1/+-2 of random k up to 4.6e8 (|a| <= 1e26, ~430 negative inputs), random 26-digit numbers [owner Q8] | Linear scan up to the cube root times out; `int(a**(1/3))`, complex cube roots of negatives, `isclose` tricks FAIL; rounded float root passes. |
| P095 | `check_dict_case(dict)` | `False` for `{}`; else True iff all keys `islower()` or all keys `isupper()` | string keys only [owner Q9]: lower-case / upper-case / mixed-case keys, keys with digits, `_`, `$`, `,` (judged by their letters), keys without any cased letter (`'1'`, `'2019'`, `''`, `'_'`, `' '`) which make the answer False; dicts of 1-60 keys | The docstring example with the int key `8` is not tested because the owner stated all tested keys are strings. |
| P107 | `even_odd_palindrome(n)` | tuple `(evens, odds)` of palindromic integers in 1..n **inclusive** | every n in 1..1000 [statement: 1 <= n <= 10^3] | Must be a tuple; list FAILs [owner Q3]. n=3 -> (1,2), n=12 -> (4,6). |
| P111 | `histogram(test)` | dict letter -> count of the letter(s) with the highest count (all ties) | single lowercase letters separated by 1-3 spaces, many with leading/trailing spaces; `''` -> `{}`; never whitespace-only [owner Q24]; up to 6000 tokens | Empty tokens ignored. Counter / defaultdict results pass (dict equality). |
| P116 | `sort_array(arr)` | sort by number of 1-bits of `abs(x)` (binary digits as Python shows them), ties by ascending (signed) value | non-negative ints up to 62 bits, duplicates, `[]`, lists up to 5000; the single negative input `[-2,-3,-4,-5,-6]` -> `[-4,-2,-6,-5,-3]` [owner Q1, Q10] | The docstring examples contradict the prose; the owner's rule wins: `[1,5,2,3,4] -> [1,2,4,3,5]`, `[1,0,2,3,4] -> [0,1,2,4,3]`. Plain ascending order, stable popcount-only sort, two's-complement counting FAIL. Must return the list (in-place sort returning None FAILs). |
| P121 | `solution(lst)` | sum of the odd elements at even (0-based) indices | non-empty lists of ints (negatives allowed; odd negatives count as odd), lengths 1..50 000 | |
| P125 | `split_words(txt)` | if txt contains whitespace: `txt.split()` (any whitespace, runs collapse, no empty strings); elif it contains `,`: `txt.split(',')`; else the number of characters `c` with `'a' <= c <= 'z'` and `(ord(c)-97)` odd | texts with 1-3 spaces, leading/trailing spaces, newlines (never tabs/CR) [owner Q11]; comma texts never contain empty pieces [owner Q19]; counting texts with upper-case, digits, punctuation, `''` -> 0, up to 1200 chars | Whitespace has priority over commas ("Hello, world" -> `["Hello,", "world"]`). Whitespace-only text is not tested (ambiguous). `txt.split(' ')` FAILs on repeated spaces/newlines. |
| P131 | `digits(n)` | product of the odd digits, 0 if there is none | every n in 1..1299 plus random/special positive ints up to 18 digits (10^k, 99..9, 2..2, ...) | Zeros are ignored (not multiplied); "all even" -> 0 (not 1). |
| P132 | `is_nested(string)` | **contiguous reading [owner Q2]**: True iff some contiguous substring is a balanced bracket sequence with nesting depth >= 2 (equivalently: in the usual stack matching, a matched pair encloses another matched pair) | `''`, every bracket string of length 1..9, hand-picked examples (`'[][][]'` False, `'[[][][`' False, `'[][]]'` False, `'[[]][['` True...), ~200 long strings (up to 469 chars, 114 of them over 300) incl. strings with no nesting by construction and near-miss variants | The HumanEval "subsequence" solution FAILs; subsequence enumeration times out (4 s). A simple O(n^2) scan passes in ~0.2 s total. Reference verified against a cubic brute force on all strings up to length 14. |
| P160 | `do_algebra(operator, operand)` | value of the expression with Python semantics (usual precedence, `**` right-associative, `//` floor division) | 1-9 operators from `+ - * // **`, non-negative int operands up to 1e6; no division by zero; exponent chains kept small so results stay modest (<= ~40 digits) | Left-to-right evaluation, true division, left-associative `**` FAIL. Reference = `eval` of the generated expression in the parent. |

## 3. Things I decided where the material was silent

* Empty list for `pairs_sum_to_zero` (`[]` -> False) and empty string for `is_nested` (`''` -> False) are tested: the
  statements allow them and every sensible solution returns False.
* Integer magnitudes: large integers are only used where the owner gave a range (`add` ~1e29, `iscube` ~1e26);
  elsewhere values stay within signed 64 bits so that numpy-style solutions are not failed for something the
  owner did not ask for.
* A returned `bool` is a number (True == 1); a returned list never equals a tuple and vice versa; ndarray / set /
  None / generator are never equal to anything -> FAIL.
* `__name__` is `"submission"` while the code is exec'd (demo blocks under `if __name__ == "__main__":` are skipped).
* Time limit for a single call is 4 s on this hardware class; the cap of 24 s for the whole call protects
  against submissions that are "just under the limit" on every input.

## 4. Self-tests (not needed at grading time)

`tests/` contains the scripts used to validate the grader: `check_refs.py` (reference solutions vs brute force
and an audit of generated inputs against the owner's constraints), `selftest.py` (about 150 correct and
deliberately wrong submissions over all 20 tasks, plus robustness cases: hangs, crashes, noise, fenced code,
missing import, custom `__eq__`...), `extra.py` (adversarial/edge cases), `timing.py` (sequential timing of
the correct solutions). All verdicts matched expectations when this file was written.
