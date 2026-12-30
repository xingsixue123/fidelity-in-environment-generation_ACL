# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. It is self-contained and needs no data files:
test inputs come from deterministic generators with fixed seeds, and expected outputs from trusted reference
implementations in the same file. `python verifier.py P047 sub.py` prints the verdict and the first problem it found.
`dev/` holds my test scripts: `run_examples.py <spec_dir>` replays the 60 graded examples (60/60 agree), and
`cases.py` holds 49 extra correct, wrong and hostile programs (49/49 as intended).

## What the examples say about the reference grader

These observations drove most of the choices below:

* **Loading:** the reference `exec`s the program unchanged and looks the function up by name. Load errors fail:
  a stray `python` first line gives NameError, `List` without the import gives NameError, an empty program gives
  KeyError. I do the same and never add imports such as `from typing import List`.
* **Tests:** it runs the original HumanEval tests first, then extra inputs (EvalPlus style). For extra inputs the
  expected values come from a *corrected* reference, not the HumanEval docstring or canonical solution:
  * P047: `median([-10,4,6,1000,10,20]) == 8.0`, not the docstring's 15.0.
  * P116: `[1,2,4,3,5]` and `[-4,-2,-6,-5,-3]`, not the docstring's lists.
  * P064: `vowels_count('') == 0`; the HumanEval canonical crashes on this.
  * P132: `is_nested('[][][]') == False`; the HumanEval canonical returns True.
* **Inputs outside the statement:** it uses some, e.g. `pairs_sum_to_zero('')`, `is_multiply_prime(-98)`,
  negative arrays in P116, and `iscube(99999999999999999999999999)`.
* **Time limit:** 4.0 s per call.

## Execution and safety (all tasks)

* **Separate process:** each `verify` call writes a small runtime and a JSON config to a fresh temp dir. It then
  runs `sys.executable runtime.py config.json` with stdin, stdout and stderr all set to DEVNULL, in a new session.
  The submission is never run inside the grader's process.
* **Fresh module:** the child `exec`s the code in a fresh module named `__submission__`, so `__name__` is not
  `'__main__'` and main-guarded code does not run. Loading gets 6 s. The entry function is looked up by name; if it
  is missing or not callable, the result is FAIL.
* **Inputs:** they are passed as `repr` strings and rebuilt with `ast.literal_eval` for every call, so a submission
  that changes its argument cannot affect later tests.
* **Per-call limit:** 4.0 s of wall-clock time (SIGALRM via `setitimer`), the same as the reference. A timeout,
  any exception (including `SystemExit`) or a crash fails the submission.
* **Hard limits:**
  * The whole child is killed (process group SIGKILL) after 22 s, so one `verify` takes at most about 23 s. This
    catches code that swallows or ignores the alarm, and long C-level calls.
  * Address space is capped at 4 GiB.
  * `PYTHONHASHSEED=0` and BLAS thread variables are set to 1.
* **Results:** the child stops at the first wrong or missing result and writes tagged JSON (never pickle). Encoding:
  * Subclasses are normalised: a `Counter` or `defaultdict` counts as a dict.
  * numpy scalars become Python scalars, and `Fraction`/`Decimal` become floats.
  * Anything else is "opaque" and equals nothing. This defeats always-equal objects; numpy arrays, generators and
    `map` objects all fail.
  * The parent re-checks every result. PASS requires every test to have a result and every result to match.
* **Comparison** follows Python `==`:
  * `True == 1` and `3 == 3.0` are equal.
  * list vs tuple is **not** equal, so P107 must return a tuple.
  * Dicts are compared regardless of order.
  * Float tolerance (`rel = abs = 1e-9`) applies only to P047, whose answers are floats.
* **The grader never raises:** `verify` catches everything and returns FAIL. Unknown task ids and non-str code
  also give FAIL.

## Per-task decisions

**Base tests:** every task includes the original HumanEval tests, which match the reference's first test calls in
the examples, plus the docstring examples. Where a docstring example is wrong, the correct value is used.

### P015 `string_sequence`

* **Inputs:** n in 0..200 (18 values).
* **Expected:** `' '.join(map(str, range(n+1)))`, exact string match.
* **Why n stops at 200:** so that correct recursive solutions do not hit Python's recursion limit.

### P019 `sort_numbers`

* **Inputs:** single-space-separated number words, including `''`, which must give `''`. Also every single word,
  repeated words (`'two two three three four five six'`), all ten reversed, and 25 random sequences of 1–20 words.
* **Expected:** words stably sorted by value.
* **Not tested:** multiple or leading spaces, because the statement doesn't define them.

### P028 `concatenate`

* **Inputs:** `[]`, empty strings, spaces, tabs and newlines, non-ASCII text, and 20 random lists.
* **Expected:** `''.join(strings)`, exact match.

### P035 `max_element`

* **Inputs:** non-empty lists only, of ints and some floats. They include:
  * all-negative lists, which catch a `max = 0` start value;
  * single elements and duplicates;
  * values down to −10^12 and up to 10^19;
  * the reference's 33-element ascending list, plus ascending and descending lists of length 40, which catch
    exponential recursion;
  * random lists of up to 60 elements.
* **Expected:** the maximum element, exact match.

### P043 `pairs_sum_to_zero`

* **Distinct** means distinct *positions*: `[0, 0]` → True and `[0]` → False, as in the reference.
* **Unusual input:** includes `''` → False, as the reference does. Submissions that call `l.sort()` on the argument
  therefore fail, as they did in the reference.
* **Other inputs:** `[]`, `[1, 0, 0]`, three-term zero sums (`[1, 2, -3]` → False), and random lists of up to 120
  elements in −1000..1000.

### P047 `median`

* **Inputs:** non-empty lists of ints or floats.
* **Expected:** the middle element for odd lengths, `(a + b) / 2` for even lengths, so
  `median([-10,4,6,1000,10,20]) == 8.0`.
* **Comparison:** numeric with tolerance 1e-9, so an int and its float are equal (`3 == 3.0`).
* **What fails:** integer division (`[6, 5]` → 5.5).

### P053 `add`

* **Inputs:** the HumanEval tests (5 fixed pairs and 100 random pairs in 0..1000), plus zero, negatives and big
  ints (10^20).
* **Expected:** `x + y`, exact match.

### P055 `fib`

* **Convention:** fib(0) = 0, fib(1) = 1, as the reference expects.
* **Inputs:** n in 0..20 plus 25, 30, 40, 50, 63, 64, 70, 71, 75, 80, 90 and 100.
* **What fails:** naive exponential recursion times out, as in the reference. Float Binet formulas are wrong from
  n = 71, so they fail too.
* **Judgement call:** I could not confirm the reference's largest n. The task asks for the exact n-th Fibonacci
  number, so I test past 70.
* **What passes:** memoised recursion is fine, since n ≤ 100.

### P064 `vowels_count`

* **Vowels:** a, e, i, o, u in either case, plus `y`/`Y` only when it is the last character.
* **Inputs:** `''` → 0, as the reference does; `'why'` → 1; `'Yellow'` → 2, because a leading Y doesn't count;
  `'syzygy'` → 1; and 20 random strings of letters. Single words only.
* **Not tested:** words with trailing punctuation or several words, because "end of word" is ambiguous there.

### P075 `is_multiply_prime`

* **True** iff a is the product of exactly 3 primes, repetition allowed: 8 = 2·2·2 → True; 30 → True; 60 → False,
  because it has 4 prime factors.
* **Inputs:**
  * every a in 0..99;
  * negatives (−98, −30, −8, …) and 0 and 1, which are all False, as in the reference;
  * the HumanEval tests up to 1001;
  * a few values in 100..400.
* **Avoided:** every input has all its prime factors ≤ 97. That way "product of three primes" and the HumanEval
  canonical (which only tries primes below 101) agree, so their ambiguity is never tested.

### P077 `iscube`

* **Expected:** an exact integer cube root of |a|.
* **Inputs:**
  * small values, negatives, and perfect cubes ± 1;
  * `987654321` and `99999999999999999999999999`, the reference's timeout tests, which catch linear scans;
  * 10^18 ± 1, 10^27 and 10^27 − 1, (10^9+7)^3 and that minus 1, and −(10^9+7)^3.
* **What fails:**
  * `int(a ** (1/3))` truncation (64 → False);
  * negative input without `abs`, which yields a complex number;
  * "close to an integer" float tests, which fail on 10^18 + 1.
* **What passes:** `round()` plus an exact cube check.

### P095 `check_dict_case`

* **Meaning of "lower/upper case":** `str.islower()` / `str.isupper()`. That gives:
  * `'5'` and `''` count as neither, so `{'p':…, '5':…, 'a':…}` → False, as in the reference;
  * `'a5'` and `'first name'` count as lower case.
* **Rules:** an empty dict gives False, and any non-string key gives False.
* **All keys checked:** `{'a','b','C'}` → False. This fails the HumanEval canonical, which only looks at the first
  two keys; the reference passed an `all()`-based solution.

### P107 `even_odd_palindrome`

* **Inputs:** n in 1..1000, counting palindromes in 1..n inclusive.
* **Expected:** a **tuple** `(even, odd)`. Returning a list fails, as Python `==` would.

### P111 `histogram`

* **Inputs:** single-space-separated lowercase letters, including `''` → {}, plus 25 random strings.
* **Expected:** a dict of all letters that share the maximum count. The order doesn't matter, and dict subclasses
  such as `Counter` are accepted.
* **Not tested:** double or leading spaces, because the statement doesn't define them.

### P116 `sort_array`

* **Expected:** sort by the number of 1s in the binary form of |x| (`bin(x)[2:].count('1')`), then by value. This
  matches the reference's `[1,2,4,3,5]` and `[-4,-2,-6,-5,-3]`, not the docstring.
* **Inputs:** negative and mixed-sign lists, as the reference uses negatives; `[]`; and random lists in 0..1000.

### P121 `solution`

* **Expected:** the sum of elements at even *indices* (0, 2, …) that are odd. Negative odd numbers count, since
  `x % 2 == 1` in Python.
* **Inputs:** non-empty lists only.

### P125 `split_words`

* **Rules, in order:**
  * if the text contains a space, return `txt.split()`. Runs of spaces collapse and leading/trailing spaces are
    dropped; the reference expects `'Hello ,Helaabc123lo? rld  !'` → `['Hello', ',Helaabc123lo?', 'rld', '!']`.
  * otherwise, if it contains a comma, split on commas;
  * otherwise, count the lowercase letters b, d, f, …, z.
* **Inputs:** ASCII only, with no tabs or newlines.
* **Avoided:** comma inputs never contain empty pieces such as `'a,,b'` or `',a'`. There, `split(',')` and the
  canonical `replace(',', ' ').split()` disagree, and the reference passed a `split(',')` solution.

### P131 `digits`

* **Inputs:** positive n only, including 20-digit numbers.
* **Expected:** the product of the odd digits, or 0 if there are none.

### P132 `is_nested`

* **Expected:** True iff some *contiguous* balanced substring is nested (depth ≥ 2). Equivalently, greedy stack
  matching finds a matched pair with something inside it.
* **Why:** this reproduces the reference's `'[][][]'` → False. The HumanEval canonical's "subsequence" reading
  returns True there and fails, as do state machines that look for a `[[]]` subsequence.
* **Inputs:** the HumanEval tests, hand-picked distinguishing strings such as `'[[][]'` → False, and 40 random
  bracket strings of length 1–16.

### P160 `do_algebra`

* **Expected:** standard Python/algebra precedence: `**` first and right-associative (2**3**2 = 512), then `*` and
  `//` left to right, then `+` and `-` left to right.
* **Inputs:** operands in 0..10 (plus a few hand-picked tests).
* **Avoided:** division by zero and enormous powers. Random tests use at most one `**`; chained `**` appears only in
  small hand-written tests.
