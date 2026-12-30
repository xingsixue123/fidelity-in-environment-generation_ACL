# DECISIONS — grader for batch_2

Deliverable: `verifier.py` (self-contained: reference solutions, seeded case generators, sandbox runner; no data
files needed). `selftest/` holds my own correct/wrong programs (`run_selftest.py`) and cross-checks of the reference
implementations (`check_refs.py`); they are not needed at grading time.

## General mechanics

* `verify(task_id, code)` never raises; any internal problem returns `"FAIL"`. Unknown task id / non-`str` code → `"FAIL"`.
* The submission is written to a fresh temp dir and run by `sys.executable -B <harness>` in a **separate process**
  (own session; the whole process group is SIGKILLed afterwards; temp dir is deleted). stdin/stdout/stderr are
  `/dev/null`, so prints/`input()` in the submission cannot break the protocol. Limits: wall clock 10 s
  (12 s for P055), RLIMIT_AS 4 GiB, RLIMIT_CPU = timeout+2, RLIMIT_FSIZE 32 MiB, no core dumps, recursion limit 3000,
  BLAS threads = 1.
* The code is `exec`'d with `__name__ == "submission"` (so `if __name__ == "__main__":` demo/doctest blocks do not
  run). Load error (syntax error, exception, `sys.exit`, hang), missing/non-callable function name → FAIL.
* The child only evaluates the inputs and returns raw outputs through a type-preserving tagged JSON file
  (None/bool/int/float/str/bytes/list/tuple/dict). **Expected values are computed in the grader process only** and
  are never put in the temp dir. Comparison is done by the grader.
* Any exception on any test input, timeout, crash, or an un-serialisable return value (set, generator, ndarray,
  Decimal, …) → FAIL. Early exit is not used: the child runs all cases of a task in one process (one verify ≈ 0.02–0.5 s
  for correct programs, ≈10 s for hangs).
* Functions are called positionally with fresh copies of the inputs; a function that mutates its argument is fine as
  long as it returns the right value. Numpy scalars (`np.int64`, `np.bool_`, …) returned by a submission are converted
  to the Python scalar, so `np.max(l)` is accepted.
* Comparison policy ("strict" unless noted): the **type must match** — `bool` vs `int` vs `float` are different
  (a task that says "return True/False" must return a real `bool`; an integer task must return an `int`, not
  `5.0`/`True`), `list` ≠ `tuple`; dicts compare by content (subclasses like `Counter` are fine), lists in order.
  Exception: P047 (median) accepts int or float if numerically equal (rel/abs tol 1e-9) because the statement itself
  shows both `3` and `15.0`.
* Test data are deterministic (`random.Random("batch2-grader-v1-<task>")`) and consist of the docstring examples,
  hand-picked edge cases, and random cases (≈35–2400 per task; exhaustive where cheap: all n in 1..1000 for P107,
  all bracket strings up to length 10 for P132, all a in 1..99 for P075, …). Reference implementations were
  cross-checked in `selftest/check_refs.py` (brute force, canonical-style code, `eval`).
* Time/size: sequence inputs are at most ~1000 elements/characters; recursion depth up to ~1000 is fine. Quadratic
  algorithms are fine for the sizes used (P043 uses a few lists of 1000). Exponential algorithms are not
  (e.g. naive recursive `fib` is fine up to n=30, which is the maximum tested).
* Local test caveat: I only had Python 3.10 (no 3.12, no numpy) available; the code uses only features valid for
  3.8–3.12 and the stdlib.

## Per-task decisions

| Task | Function | Valid inputs used | Expected / comparison |
|---|---|---|---|
| P015 | `string_sequence(n)` | int n = 0..999 | `" ".join(map(str, range(n+1)))`, exact `str` |
| P019 | `sort_numbers(s)` | `""` or words zero..nine separated by single spaces (dups, 1–80 words) | numeric order, joined by single space; `""` → `""` (empty input is treated as valid, the natural empty sequence) |
| P028 | `concatenate(list_of_str)` | lists of str, incl. `[]`, empty strings, unicode, up to 500 items | `"".join`, exact `str` |
| P035 | `max_element(l)` | non-empty lists of ints/floats (all-negative, single, big ints, ≤700 items); no int/float ties | `max(l)`, **type-strict** (returns the element itself) |
| P043 | `pairs_sum_to_zero(l)` | lists of ints incl. `[]`, ≤1000 items | True iff two elements at *different positions* sum to 0. Hence `[0, 0]` → True, `[0]` → False, `[x]` → False, `[3,3]` → False. This is the standard reading of "two distinct elements" (distinct list items) and is consistent with all doctests. Strict `bool`. |
| P047 | `median(l)` | non-empty lists of ints/floats, ≤1000 items | true median (mean of two middle values for even length, true division). **The docstring example `median([-10,4,6,1000,10,20]) -> 15.0` is wrong** (sorted list is `[-10,4,6,10,20,1000]`, median 8.0); I follow the mathematical definition and the first example, not that typo. |
| P053 | `add(x, y)` | ints (negative, zero, huge allowed — signature says `int`) | `x+y`, exact `int` (so e.g. bit-twiddling adders that loop forever on negatives fail) |
| P055 | `fib(n)` | int n = 0..30 | F(0)=0, F(1)=1, F(2)=1, … (consistent with fib(1)=1, fib(8)=21, fib(10)=55); exact `int` (float/Binet results fail). n=0 is included (standard indexing), max n=30 so naive double recursion still passes in time. |
| P064 | `vowels_count(s)` | non-empty alphabetic words, mixed case | count of a,e,i,o,u (either case) + 1 if the last letter is y/Y. Empty string, digits, spaces etc. are not tested (a "word"). |
| P075 | `is_multiply_prime(a)` | **1 ≤ a ≤ 99** (all of them) | True iff a has exactly 3 prime factors **counted with multiplicity** (so 8=2·2·2, 12, 18, 27, … are True; repetition is not forbidden by the statement). Values ≥ 100 are outside the stated domain and are not tested; 0/negatives not tested. Strict `bool`. |
| P077 | `iscube(a)` | any int: −300..300, k³, k³±1, k³±2 for \|k\|≤100 and some k up to 10⁶ (a up to 10¹⁸), random | exact integer cube test; negative cubes are cubes (`iscube(-1)` True); strict `bool` |
| P095 | `check_dict_case(d)` | dicts; keys: strings made of letters (with optional digits/`_`/space, always ≥1 cased letter, so `islower/isupper` vs `==lower()` agree) and non-str keys (int, float, None, tuple, bytes, bool); 1–8 keys, incl. violating key in the *last* position | `False` for `{}`; True iff **all** keys are `str` and all lowercase, or all `str` and all uppercase. Keys without cased letters (`""`, `"1"`) are not tested (ambiguous). The original benchmark's reference only inspects the first two keys; I follow the statement (all keys). Strict `bool`. |
| P107 | `even_odd_palindrome(n)` | every n in 1..1000 | `(even_count, odd_count)` of palindromes in 1..n inclusive; must be a **tuple** of ints (a list fails: statement says tuple) |
| P111 | `histogram(s)` | `""` or single-space separated lowercase letters | dict {letter: count} of all letters with max count; `""` → `{}`; dict equality (key order irrelevant), int values |
| P116 | `sort_array(arr)` | lists of **non-negative** ints (incl. `[]`, 0, duplicates, big values) | sorted by popcount ascending, ties by value ascending (`[1,5,2,3,4]` → `[1,2,4,3,5]`); must return a `list`. **The docstring examples contradict the prose** (examples 1 and 3 show a plain numeric sort, example 2 uses negatives although the statement says non-negative, example 3 is not even valid syntax); no program can satisfy both. I follow the prose rule (the primary specification). Negative inputs are outside the stated domain and are not tested. |
| P121 | `solution(lst)` | non-empty int lists incl. negatives/zeros (≤800 items) | sum of odd elements at even 0-based indices (checked against the 3 examples); strict `int` |
| P125 | `split_words(txt)` | see below | first rule that applies: contains `" "` → list split on spaces; else contains `","` → list split on commas; else int = number of lowercase letters among b,d,f,h,j,l,n,p,r,t,v,x,z (alphabet position odd, a=0). Strings are plain ASCII; **only the space character is used as whitespace** and there are never leading/trailing/consecutive separators or empty fields (behaviour for those, and for tabs/newlines, is ambiguous in the statement and is not tested). Commas inside whitespace-split words are kept (`"Hello world,!"` → `["Hello","world,!"]`). Uppercase letters, digits and punctuation are not counted. `""` → `0`. Returns exact `list` of `str` or `int`. |
| P131 | `digits(n)` | positive ints (1..1500, assorted up to 10¹⁸ incl. zeros inside) | product of odd digits, `0` if there is no odd digit; strict `int` |
| P132 | `is_nested(s)` | strings over `[`/`]`, length 0..60 (all strings up to length 10 exhaustively) | True iff `"[[]]"` is a subsequence (⇔ some valid bracket subsequence contains a nested bracket; verified by brute force for lengths ≤12 and against the benchmark's greedy reference). `""` → False. Strict `bool`. |
| P160 | `do_algebra(operator, operand)` | operator ∈ {`+`,`-`,`*`,`//`,`**`}, 2–9 non-negative int operands, no division by zero, exponent chains kept small so results stay < 3000 bits | value of the expression with **normal Python precedence/associativity** (`**` right-associative and above `*`,`//`, then `+`,`-`, left-assoc), i.e. what `eval` of the joined string gives; e.g. `['-','*'],[10,2,3]` → 4, `['**','**'],[2,3,2]` → 512. Strict `int` (checked against `eval` in `check_refs.py`). |

## Judgement calls worth knowing

* "Strict type" choices (bool/int/float, list/tuple) follow the wording of each statement ("return True/False", "return a
  tuple", "return a list"). A submission returning `1`/`0` for a True/False task, or `5.0` for an int task, FAILS.
* Where a docstring example contradicts the prose/mathematical definition (P047 `15.0`, P116 examples) the prose wins;
  where the statement fixes the domain (P075 `a<100`, P116 non-negative, P095/P125 well-formed inputs), inputs outside
  of it are not tested.
* No submission is rewarded for passing only the docstring examples: all tasks have edge cases targeting the typical
  mistakes (e.g. P043 single zero / `[0,0]`, P077 `int()` without rounding / negatives, P095 violating key at
  the end, P121 odd-index sums, P132 `'[[' and ']]'` heuristics, P160 left-to-right evaluation / left-associative `**`,
  P064 lower-case-only `y`, P055 `fib(0)`).
