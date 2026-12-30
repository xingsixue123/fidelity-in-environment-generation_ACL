# Grader decisions

Deliverables: `verifier.py` (`verify(task_id, code) -> "PASS" | "FAIL"`) and `tests_data.json` (test
inputs and expected outputs, loaded from next to `verifier.py`). `build_tests.py` regenerates
`tests_data.json` deterministically and holds the reference implementations. `selftest/selftest.py`
holds the grader's self-tests. The task owner's answers (Q1–Q32) are binding. Where they leave a
point open I made the choice and say so below, marked **(my choice)**.

## How a submission is run (all tasks)

* **Run as submitted, no rescue.** The code is written byte-for-byte to `submission.py` in a new
  private temp directory. It is compiled and executed as a real module in a fresh
  `sys.executable -B` subprocess. The grader never pulls code out of markdown fences or prose,
  never adds imports (no `from typing import List`, no `import math`) and never supplies helpers
  such as P032's `poly`. Fences or prose therefore give a SyntaxError (FAIL). A missing import
  that is actually used gives a NameError (FAIL). Body-only completions FAIL.
* **Function lookup.** After the program has run, the grader calls whatever is bound to the task's
  function name in the module namespace, so `strlen = len` works and the last binding wins. A
  name that is missing or not callable → FAIL.
* **`if __name__ == "__main__":` blocks do not run** **(my choice, Q6)**. The program runs as a
  module named `solution`, the way an import would run it. Leftover demos, `input()` calls,
  `unittest.main()` (which calls `sys.exit`) or self-test asserts in a main guard say nothing
  about the function, so they must not turn a correct function into a FAIL. Unguarded top-level
  code does run. If it raises, including `SystemExit` or `EOFError` from `input()` (stdin is
  `/dev/null`), the result is FAIL. `sys.argv` is `[path of submission]`.
* **One process per verify call, tests in a fixed order.** All test inputs of the task are run
  one after another in the same child process, so caches and global state persist between calls
  as they would in normal use. (A mutable-default accumulator bug therefore FAILs.) Every call
  gets fresh argument objects. Mutating the arguments is allowed (Q24), and only the return
  value is checked.
* **Any exception FAILs.** This covers `BaseException` raised from a call (including
  `RecursionError`, `SystemExit` and `KeyboardInterrupt`) and a crash or exit of the child such
  as `os._exit` or a signal. The default recursion limit (1000) is left unchanged (Q25). Calls
  are made from module level of the harness, so the submitted function starts at frame depth 2.
  The deepest natural recursion in the tests is 952 Collatz steps (owner: about 961), and a
  naive recursive Collatz solution passes.
* **Time limits** (Q8). Each test input gets **4.0 s** of wall-clock time, measured in the child
  around the call. That is max(4 s, 4 × reference time), and every reference call here takes
  milliseconds. A call over 4.0 s → FAIL. There is no retry. A parent-side watchdog kills a
  child that has sent nothing for 4 s + 1 s slack. Interpreter start-up plus executing the
  program (imports, top-level code) gets 10 s **(my choice; this phase is not a test input)**.
  The README caps a verify call at about 30 s, so the whole child run is also capped at **27 s**.
  That cap only bites for a program averaging more than about 0.25–0.5 s on every input. The
  largest suite has 108 inputs, and P032 was trimmed to 77 for this reason. Correct reasonable
  solutions finish a whole suite in well under a second.
* **Determinism (my choice, Q26).** Test inputs are fixed and stored in `tests_data.json`. No
  inputs are generated at verify time. The child runs with `PYTHONHASHSEED=0`, and `random` is
  seeded with 0 before the program runs, so the same code gets the same verdict, apart from
  timing near a limit. Each submission runs once. A randomized algorithm such as random-base
  Miller–Rabin is judged on that single run.
* **Resource caps (my choice, Q25/Q7).** `RLIMIT_AS` is 4 GiB, so a memory bomb gets a
  MemoryError and FAILs instead of hurting the host. `RLIMIT_FSIZE` is 64 MiB and core dumps are
  off. BLAS/OpenMP threads are pinned to 1, which keeps numpy's address-space use small and
  timings stable. The child runs in its own session, and the whole process group is SIGKILLed
  when grading ends, which also removes stray threads and forked children. The temp directory
  is deleted afterwards. The environment is inherited, so numpy stays importable, but variables
  that change semantics are removed: `PYTHONWARNINGS`, `PYTHONOPTIMIZE`, `PYTHONSTARTUP`,
  `PYTHONINTMAXSTRDIGITS` and the like.
* **Isolation level (my choice, Q7).** The grader is built against accidental misbehaviour:
  loops, crashes, prints, `input()`, `exit()`, threads, memory and forks. It also takes cheap
  steps against tampering. The child receives only the test inputs, never the expected outputs.
  All comparisons happen in the grader process. Results come back over a dedicated pipe fd, so
  anything printed to stdout or stderr is discarded and cannot forge a verdict. The program runs
  in an empty temp directory whose `sys.path[0]` contains no grader files, so it cannot import
  them or open them by relative path. Results are sent as tagged JSON, never pickle, and the
  parent decodes them defensively. This is not a security sandbox: a deliberately malicious
  program running as the same user could still find and read `tests_data.json` by absolute path
  or forge protocol messages. That is out of scope.

## How results are compared (Q1)

The child turns each return value into a tagged form and the parent rebuilds it:

* Exact `list` and `tuple` keep their container type. Anything else is "unaccepted" and never
  equals an expected value: generators, `map`/`filter` objects, sets, dicts, numpy arrays, and
  **list/tuple subclasses such as namedtuple**. The owner's rule is "container types must match
  exactly". A list where a tuple is expected FAILs, and the reverse also FAILs.
* Scalars are compared with plain Python `==` against the expected value, so value-equal
  answers of another type PASS. Examples: `15.0` for `15`, `1`/`0` for `True`/`False`, `MyInt(3)`
  for `3`, `Fraction`/`Decimal` values. numpy scalars (`np.int64`, `np.float64`, `np.bool_`,
  `np.str_`) are converted to the equal Python scalar first. Elements inside containers follow
  the same rule.
* `None` is only equal to `None`, so `prod_signs([])` must return exactly `None`.
* P002 and P032 use special checkers, described below.

## Per task

Counts are the number of test inputs. The base examples from each docstring are always included.

### P000 `has_close_elements` (107 tests)
The answer is True iff some pair i<j has `abs(a-b) < threshold`, using ordinary float
subtraction (Q10). Sorting and comparing neighbours is equivalent, because float subtraction is
monotone. Inputs: lists of 0–40 floats (a few int lists), always with a positive threshold.
The suite includes `[]` and `[1.0]` (→ False, Q27). It has exact-boundary cases that must be
False, such as `([1.0,2.0,3.0,4.0,5.0], 1.0)`. It has rounding-dependent cases that follow the
float result, such as `([1.0,2.0,3.0,2.9,5.0,6.0], 0.1)` → False,
`([0.1,0.5,1.0,1.5,2.0], 0.4)` → False and `([0.1,0.3], 0.2)` → True. There are also duplicates,
and random lists whose threshold is the exact minimum gap, the next float above it, or nearby
values. `<=`, Decimal and unsorted-neighbour solutions FAIL.

### P002 `truncate_number` (71 tests) — tolerance checker
The expected value is `number - int(number)`. The returned value must be a real number (int,
float, bool, Fraction, Decimal or numpy equivalents) that is finite and within **1e-6 absolute**
of the expected value (Q11). Inputs are positive floats only (Q12). They include tiny values
whose `str()` uses exponent notation (1e-5 … 1e-13 … 1e-323), integer-valued 1.0 and
1000000000.0 (→ 0.0, Q28), values up to 2.9e9, and random values across these ranges. A string
`split('.')` solution FAILs. Rounding to 6 or more decimals passes.

### P006 `parse_nested_parens` (52 tests)
The answer is a list of the maximum depth of each space-separated group. `''` → `[]` (Q13), not
`[0]`. Every group is balanced and groups are separated by single spaces. There are no leading,
trailing or repeated spaces. Strings are at most 181 characters, with random balanced groups up
to depth 21. The result must be a `list`.

### P009 `rolling_max` (55 tests)
`[]` → `[]`. Inputs are lists of up to 40 ints, including negative values (so a solution that
starts at 0 fails) and big ints. The result must be a `list`; a tuple, generator or `accumulate`
object FAILs.

### P022 `filter_integers` (52 tests)
Keep elements with `type(v) is int` (Q2). `True`/`False` are dropped, for example
`[True, False, None, 0, -10, 'test', [], {}, 3.14]` → `[0, -10]`. Integer-valued floats such as
3.0 are dropped. Ints inside nested lists, tuples, sets or dicts are not extracted. Inputs also
include strings of digits, complex numbers, bytes and big ints. No numpy values are used.

### P023 `strlen` (59 tests)
The answer is Python `len()`, counting code points (Q29). The suite includes 30 strings with
non-ASCII text (accented Latin, Greek, Cyrillic, CJK, a ligature, a few emoji, a combining
accent), whitespace and control characters, and strings up to 300 characters. UTF-8 byte
counts FAIL.

### P032 `find_zero` (77 tests) — residual checker
The result must be a finite real number (int, float, Fraction, Decimal or numpy float; not
complex, not a list or array). It passes iff `abs(poly(xs, x)) <= 1e-4`, with `poly` copied
verbatim from the stub (`math.pow`) and evaluated in the grader (Q15, Q16). Any real root is
fine. All-zero lists (`[0, 0]` and eight zeros) accept any finite number. Inputs follow Q17:
integer coefficients in even-length lists of 2–20 entries. 35 tests have a coefficient above
1000, up to 1.9e9. 16 lists end in 0, some with even effective degree (for example
`x²+x-7` as `[-7, 1, 1, 0]`, where a doubling bracket overflows). 33 tests have several real
roots, and a few have roots as large as 1.9e9. **Fairness filter (my choice):** each
polynomial's real roots are computed exactly with a Sturm sequence over rationals. A polynomial
is kept only if every real root is simple, roots are not clustered, and the nearest double to
every root and its ±1-ulp neighbours have residual ≤ 2e-5 (±2 ulps ≤ 5e-5). So any method that
lands within about 2 ulps of any real root passes with margin. Only methods that are not
accurate to nearly full double precision can fail on accuracy, such as 1e-10 bisection or
unpolished roots, as the owner intends. Dividing by `xs[-1]`, assuming odd degree, or calling
`poly` without defining it FAILs.

### P039 `prime_fib` (12 tests)
n = 1…12, where n = 12 → 99194853094755497 (Q18). Trial division up to sqrt(p) exceeds 4 s on
n = 12 and FAILs. Miller–Rabin or a similar test is needed.

### P052 `below_threshold` (56 tests)
The answer is `all(x < t)`. An element equal to t is not below it, and an empty list → True for
t = 5, 0 and −1 (Q30). Lists of up to 40 ints include negatives and thresholds set to max,
max±1 or random values. Two cases use floats.

### P063 `fibfib` (44 tests)
n = 0…30 plus 33, 40, …, 100, 101, 102 (Q19). Exponential recursion times out around n ≈ 30.
Memoised recursion passes (depth ≤ about 100). Expected values are exact ints, so float
arithmetic FAILs from n ≈ 75.

### P076 `is_simple_power` (108 tests)
The answer is True iff `n**k == x` for some integer k ≥ 0 (Q20). So x == 1 is always True,
`(0,0)` → True, `(0,2)` → False, `(1,0)` → True, `(-1,0)` → False, `(16,-2)` → True,
`(-2,-2)` → True and `(-8,2)` → False. Other cases are `n = ±1` and negative x with negative n.
Values go up to about 4.7e21 (Q31), for example `68556123457**2 ± 1`, `3**40 ± 1`, `2**72` with
n = 2, 4, 8, 16, 32 and `10**21`. Float-log checks FAIL, for example on `(125, 5)` and those
large values. All inputs are ints.

### P099 `closest_integer` (90 tests)
Expected = `float(value)` rounded half away from zero, computed exactly on that float (Q32).
Tested forms (Q21) are trailing zeros, leading zeros, a trailing dot, a leading dot, `-0`, ties
(`'14.5'`, `'-2.5'`, `'.5'`, `'-.5'`), and long strings. Inputs beyond 2**53 follow float
semantics: `'39456789009000000001'` → 39456789008999997440, and exact Decimal solutions FAIL. No
`+`, exponent notation or whitespace. **(my choice)** Inputs were chosen so that float- and
decimal-based reasoning agree everywhere except on those beyond-2**53 cases. Nothing sits in
[2**52, 2**53) or right next to .5 at full precision, where `int(x + 0.5)` style code breaks for
float reasons the owner did not mention.

### P102 `choose_num` (60 tests)
Positive ints up to 1,000,001 with ranges up to about 12,300 wide. The suite includes x > y
(→ −1), x == y odd and even, and ranges with no even number.

### P112 `reverse_delete` (55 tests)
The answer is exactly a `tuple` `(str, bool)`. A list FAILs, and so does a namedtuple (exact
container type, Q1). The bool may be any value `==` to it, such as 1/0. Inputs are strings over
small alphabets, so palindromes are common, plus empty `s` and/or `c`, case-sensitive cases and
spaces.

### P123 `get_odd_collatz` (53 tests)
The answer is a sorted `list` of the distinct odd values in the sequence, with 1 → `[1]`.
n goes up to about 6.9e33, with at most 952 steps (owner: about 961), so naive recursion fits
the default limit and float division (`n / 2`) FAILs on big n.

### P124 `valid_date` (106 tests)
Strict `mm-dd-yyyy` (Q3): length 10, `-` at indexes 2 and 5, and the other 8 characters ASCII
digits. Month 1–12. Day 1–31, 1–30 or 1–29 by month. Feb 29 is valid in every year
(`'02-29-2021'` → True). The year value is not checked (`'01-01-0000'` → True). One-digit parts,
short or long years, any surrounding whitespace (`'06-04-2020 '`, `'06-04-2020\n'`) and other
separators → False. `strip()`-based, `re.match(...$)` and `strptime` solutions FAIL.
**(my choice)** There are no tests where a strict digit check and an `int()` conversion of
correctly sized parts disagree (`'+3-11-2000'`, `' 3-11-2000'`, Unicode digits). The owner did
not mention such strings.

### P126 `is_sorted` (61 tests)
True iff the list is non-decreasing and no value occurs 3 or more times (from the examples:
`[1,2,2,3,3,4]` → True, `[1,2,2,2,3,4]` → False). Inputs are non-negative ints only, including
`[]`, single-element lists, sorted lists with doubles and triples, one adjacent swap, and random
lists.

### P127 `intersection` (72 tests)
The intervals are passed as **2-element lists** (Q24). The length is
`min(ends) - max(starts)`, and the answer is `"YES"` iff that length is prime. Length ≤ 1 or
disjoint intervals → `"NO"`. Lengths reach about 1.1e9, including large primes (1000000007,
999999937, 1100000009, 1073741789, 1073741827), squares and products of large primes, and
Carmichael numbers (561, 1105, 41041, 825265). A linear primality scan times out, and a Fermat
test FAILs. The answer must be the exact string; a bool FAILs.

### P128 `prod_signs` (54 tests)
`[]` → exactly `None`. Otherwise the answer is the sum of magnitudes times the product of signs.
Inputs are int lists of up to 40 elements, with and without zeros.

### P135 `can_arrange` (51 tests)
The answer is the largest i with `arr[i] < arr[i-1]`, else −1, and `[]` → −1. Inputs are lists
of distinct ints, including negatives, sorted lists with one swap, and random permutations.
