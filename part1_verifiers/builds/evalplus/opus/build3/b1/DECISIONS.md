# Grader decisions: batch_1

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. It also has `verify_detailed(task_id, code) -> (verdict, reason)` for debugging, and you can run it from the command line with `python verifier.py TASK_ID file.py`. Nothing outside the Python 3.10+/3.12 standard library is needed. numpy is optional: it is never imported by the grader.

## 1. How a submission is run

* **Test data.** Each task has fixed cases (the statement's examples, typical edge cases and hand-picked traps) plus random cases. The random cases come from `random.Random("batch_1/<task_id>")`, so every call sees the same data. Expected outputs come from trusted reference implementations inside `verifier.py`. Those references were cross-checked against independent implementations; see `selftest/`.
* **Isolation.** Each `verify` call writes the code, the pickled arguments and a small harness into a fresh temporary directory. It then runs `sys.executable harness.py` in that directory with these settings:
  * stdin, stdout and stderr all go to `/dev/null`;
  * the child gets its own session and process group;
  * the child sets these limits on itself: `RLIMIT_AS` 4 GiB, `RLIMIT_CPU` 20 s and `RLIMIT_FSIZE` 64 MiB;
  * BLAS thread counts are set to 1.

  When the run ends, normally or not, the whole process group gets SIGKILL and the temporary directory is deleted. Expected outputs are never sent to the child.
* **Wall-clock limit.** All cases of one task share a 10 s budget, measured from process start. Correct solutions finish in about 0.02–0.4 s. If the budget runs out, the verdict is FAIL. A `verify` call therefore takes at most about 10–11 s.
* **Loading the program.**
  * The code is compiled and exec'd as a module named `solution`, with `__name__ != "__main__"`. Code under `if __name__ == "__main__":` therefore does not run.
  * A leading UTF-8 BOM is stripped.
  * Markdown fences are not stripped: a fenced program is a syntax error.
  * The following give FAIL: a syntax error, any exception at import time (including `SystemExit`, `EOFError` from `input()`, failing self-test asserts), a missing function, or a name that is not callable.
* **Statement preamble injection.** Before the submission is exec'd, the module namespace gets exactly the imports and helpers that the problem statement itself contains:
  * `from typing import List` for P000 and P006;
  * `List, Tuple` for P009;
  * `List, Any` for P022;
  * `import math` and the given `poly` function for P032.

  So a program that uses `List[...]` annotations, or calls the statement's `poly`, without copying the import or helper is graded on its function and not on the missing boilerplate. Anything the submission defines itself overrides these names.
* **Calls.**
  * Every case calls the function with a freshly unpickled copy of its arguments, so mutating the input does no harm.
  * All cases run one after another in the same process, so the function must also behave correctly when called repeatedly (for example, mutable default arguments that leak state between calls give FAIL).
  * The first exception raised by a call gives FAIL, and that includes `SystemExit`. So does the child dying, for example through `os._exit`, a segfault or the memory limit.
* **Return values** are serialised in the child as type-tagged JSON: None, bool, int, float, str, list, tuple, numpy bool/int/float scalars, Decimal and Fraction. Any other type is marked "unsupported" and never equals anything. Example: a generator or ndarray returned where a list is expected gives FAIL. Self-referencing structures and outputs with more than 2,000,000 nodes give FAIL.

## 2. How outputs are compared (all tasks unless stated otherwise)

| expected | accepted actual value |
|---|---|
| `bool` | a `bool` or numpy bool with the same value. `0`/`1`, `None` and other truthy/falsy values are rejected, because the statements specify True/False. |
| integer | any real number (int, float, Decimal, Fraction, numpy int/float) whose value is exactly equal. `bool` is rejected. So `15.0` for `15` passes, matching Python `==`, but `2**60+1` approximated by a float does not. |
| `str` | an identical `str` (case-sensitive, e.g. `"YES"`, not `"yes"`). |
| `None` | only `None`. |
| list / tuple | the same container type as specified (P112 must return a *tuple*; list-returning tasks must return a *list*), the same length, and elements compared recursively with the rules above. |

Floating point outputs (P002, P032) use tolerances described per task below.

## 3. Per-task decisions

### P000 has_close_elements(numbers, threshold) — 177 cases
* **Valid inputs.** Lists of floats with 0–1000 elements; `threshold > 0`.
* **Expected result.** True iff two *different positions* i≠j satisfy `abs(a_i - a_j) < threshold`. "Closer than" is **strict**: distance == threshold gives False, so `<=` solutions fail.
* **Ties.** Exact ties are tested only with dyadic values (multiples of 0.25/0.125). For those values float subtraction is exact, so every reasonable implementation computes the same distance.
* **Random cases.** Any case where the minimal gap is within 1e-9·max(1,t) of the threshold is discarded. This avoids verdicts that depend on decimal-vs-binary rounding, such as `2.8-2.5` versus `0.3`.
* **Contents.** Duplicates, the empty list, single-element lists, and two large lists (200 and 1000 elements). O(n²) solutions are fast enough.
* **Output.** `bool`.

### P002 truncate_number(number) — 174 cases
* **Valid inputs.** Positive floats, including:
  * integral floats such as `5.0`, which give `0.0`;
  * values in (0,1);
  * values up to 1e7;
  * a few extreme but valid floats: `1e-05`, `2.5e-07`, `1e16`, `1e20`.
* **Reading the statement.** "Integer part" is taken as floor: the docstring adds "leftover part always smaller than 1", so `3.0` gives `0.0`.
* **Expected result.** `number - floor(number)`. Accepted: any real number within an **absolute tolerance of 1e-6**.
* **Consequences.** Solutions based on string splitting crash on values whose `str()` uses an exponent (e.g. `1e-05`) and FAIL. Rounding to 2 decimals also FAILs.

### P006 parse_nested_parens(paren_string) — 165 cases
* **Valid inputs.** 1–8 groups separated by **single spaces**, with no leading or trailing spaces. Each group is a non-empty balanced parenthesis string; a group may be a concatenation such as `()()`. Nesting depth goes up to about 46.
* **Not tested.** The empty string and multiple or leading spaces. The statement does not say what those should give.
* **Output.** A list of ints, the maximum depth of each group in order.

### P009 rolling_max(numbers) — 162 cases
* **Valid inputs.** Lists of ints, including negative and large (±1e12) values, with 0–1000 elements. The empty list gives `[]`.
* **Output.** A list of running maxima. A tuple, generator or ndarray gives FAIL.

### P022 filter_integers(values) — 159 cases
* **Valid inputs.** Lists of arbitrary Python values: int (small, negative, ±1e20), float (including integral floats like `2.0`), str (including digit strings like `"5"`), None, list, dict, tuple, set, frozenset, complex and bytes.
* **Integer means an object of type `int`.** Integral floats (`2.0`) and digit strings are *not* integers. Order and duplicates are preserved.
* **Bools are excluded from the inputs.** `True` is an `int` subclass, and the statement doesn't say whether it counts as an integer. So `isinstance(x, int)`, `type(x) is int` and `... and not isinstance(x, bool)` are all accepted.
* **Output.** A list.

### P023 strlen(string) — 139 cases
* **Valid inputs.** ASCII and non-ASCII strings (accents, CJK, emoji, whitespace, newlines), of length 0 up to 100,000.
* **Length means `len()`,** i.e. the number of code points. Byte length and stripped length FAIL.

### P032 find_zero(xs) — 126 cases
* **Valid inputs.** Coefficient lists of **even length (2–10)** whose **last (highest-degree) coefficient is non-zero**. This guarantees a real root, and it is how I read "largest non zero coefficient". The set contains:
  * 60 HumanEval-style lists: integer coefficients in [-10, 10], with zeros replaced by 1;
  * 20 integer lists in which *interior or constant coefficients may be zero*, e.g. `x³+1` or `x³`;
  * 25 lists of real coefficients with |c| in [0.5, 10];
  * fixed cases: the examples, multiple roots such as `(x-1)³` and `(x-1)²(x-2)`, `(x-1)…(x-5)`, `x³+1000` and `x-1000`.
* **Answer.** Any real root is accepted; the statement says "returns only one zero point, even if there are many". The result must be a finite int, float or numpy float. Complex values, None and NaN give FAIL.
* **Acceptance test.** Evaluation uses exact rational arithmetic on the float that was returned. The answer `x` passes if either holds:
  1. `|poly(xs, x)| < 1e-4`. This is the usual residual check, and it also covers even-multiplicity roots.
  2. `poly` vanishes or changes sign on `[x-d, x+d]` with `d = 1e-6·max(1,|x|)`, which means a true root lies within relative 1e-6. This keeps accurate answers on steep polynomials from being rejected because the residual is large.

  Bisection to 1e-7 or better and converged Newton/secant iterations pass. Coarse answers (1e-2), linear-only formulas and reversed coefficient order FAIL. So do Newton iterations that divide by a zero derivative, e.g. starting at 0 on `x³+1`.

### P039 prime_fib(n) — n = 1..11
* **Expected values.** 2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073.
* **Why n ≤ 11.** n = 11 still needs only ordinary sqrt trial division (≈54k divisors). It is included so that a hardcoded list of the first 10 values FAILs. n = 12 is 99194853094755497, which would require a probabilistic primality test, so it is not used.
* **Speed.** Trial division up to p rather than √p is too slow by n = 10 and FAILs on the 10 s limit.

### P052 below_threshold(l, t) — 166 cases
* **Valid inputs.** Lists of ints, some containing floats such as 4.5, with 0–20 elements. `t` is an int.
* **Expected result.** True iff every element is `< t`, **strictly**: an element equal to `t` gives False. The empty list gives True.
* **Output.** `bool`.

### P063 fibfib(n) — n = 0..30, 35, 40, 50, 64, 100, 128, 200, 256, 300
* **Exact big ints.** Results are exact (fibfib(300) has 80 digits).
* **Efficiency is required.** The statement explicitly asks to "efficiently compute" the value. The naive exponential triple recursion cannot finish n ≈ 30 within the 10 s budget and therefore FAILs. Iterative and memoised (`lru_cache`) solutions pass.
* **Why n ≤ 300.** It keeps memoised recursion well inside Python's default recursion limit.

### P076 is_simple_power(x, n) — 201 cases
* **Valid inputs.** Positive integers `x ≥ 1`, `n ≥ 1`, with `x` up to 2⁶³. Not tested: x = 0, n = 0 and negative values, because the intended answers there are unclear.
* **Expected result.** True iff `x == n**k` for some integer k ≥ 0. So x = 1 is True for every n, and with n = 1 only x = 1 is True (`is_simple_power(3, 1)` is false).
* **Traps.** The tests include:
  * exact powers whose float logarithm is inexact, e.g. `log(1000, 10) = 2.9999999999999996` and `log(243, 3)`;
  * near misses `n**k ± 1`;
  * big powers such as 2⁶⁰±1 and 10¹⁸+1;
  * n = 1 cases, where a `while p < x: p *= n` loop never ends.

  Log-based solutions that don't verify with integer arithmetic FAIL, and so does an unguarded loop for n = 1.
* **Output.** `bool`.

### P099 closest_integer(value) — 186 cases
* **Valid inputs.** Plain decimal strings `-?\d+(\.\d+)?`:
  * integer parts up to 10⁶;
  * up to 4 fractional digits;
  * trailing zeros such as `"14.50"`;
  * many exact halves, `0`, and small negatives like `"-0.4"`, which gives 0.

  Not tested: whitespace, `+`, exponents, leading-dot or trailing-dot forms, and more than about 10 significant digits. Without that last limit, float-based solutions would be at the mercy of binary rounding.
* **Expected result.** The exact decimal value rounded half **away from zero** (`Decimal … ROUND_HALF_UP`). Python's banker's `round()`, truncation and `floor(x+0.5)` FAIL. The result is compared by value, so `15.0` or `Decimal('15')` is accepted.

### P102 choose_num(x, y) — 172 cases
* **Valid inputs.** Positive **integers** in 1..10⁵, including x > y, x == y (odd and even), and adjacent values. Non-integer "positive numbers" are not tested, because the examples and the expected behaviour only make sense for integers.
* **Expected result.** The largest even integer in [x, y], else -1.

### P112 reverse_delete(s, c) — 165 cases
* **Valid inputs.** Lowercase ASCII strings: built palindromes with noise characters inserted, broken palindromes, an empty `s` or `c`, `c` containing characters absent from `s`, and `c` with repeated characters.
* **Deletion.** Delete every character of `s` that occurs anywhere in `c`. This is a character-set deletion, not substring removal.
* **Output.** A **tuple** `(str, bool)`. A list, or `'True'` as a string, gives FAIL.

### P123 get_odd_collatz(n) — 140 cases
* **Valid inputs.** Positive integers, mostly ≤ 10⁶, with some up to 10¹² and specials 1, 27, 837799 and powers of two.
* **Output.** An ascending list of the distinct odd values in the Collatz sequence, including n itself if odd, and 1. Elements are compared by value, so `int(n/2)`-style code that stays exact passes.

### P124 valid_date(date) — 256 cases
* **Rules exactly as written.** The format is `mm-dd-yyyy`; month 1–12; day 1–31 / 1–30 / 1–29 for the three month groups. There is **no leap-year rule**: `02-29-2001` is True and `02-30-2000` is False, so `datetime.strptime` and `calendar` based solutions FAIL. Day 30 and 31 are valid in 31-day months. The well-known HumanEval reference solution has an operator-precedence bug (`... and day < 1 or day > 30`) that rejects every day > 29; that behaviour FAILs here.
* **Format ambiguity is avoided.** The statement doesn't settle whether `4-5-2020`, `03-11-20000` or `" 03-11-2000"` follow "the format". So every test input is either:
  * exactly `dd-dd-dddd` with ASCII digits (values may be invalid, e.g. month 00 or 13, day 00 or 32 or 99), or
  * malformed in a way that every reading rejects: empty, `/` or `.` separators, missing or extra parts, letters, `yyyy-mm-dd`.

  Each input is checked to get the same answer under a strict format reading and under a lenient `split('-')`+`int()` reading. Years are 1000–9999.
* **Output.** `bool`.

### P126 is_sorted(lst) — 200 cases
* **Valid inputs.** Lists of non-negative ints with 0–40 elements, as the statement says to assume.
* **Expected result.** False if any value occurs **3 or more times**, as in the examples `[1,2,2,3,3,4]` → True and `[1,2,2,2,3,4]` → False. Otherwise True iff the list is non-decreasing. Empty and single-element lists give True.
* **Output.** `bool`.

### P127 intersection(interval1, interval2) — 271 cases
* **Valid inputs.** Tuples `(a, b)` of ints with a ≤ b (as stated), coordinates up to ±10⁴. Covered: disjoint, touching, nested, identical and partially overlapping intervals, plus targeted intersection lengths 0–31, 97, 100, 997, 1000, 7919 and 7921.
* **Expected result.** The intersection length is `min(b) - max(a)`, as in the examples: (1,3)∩(2,4) has length 1, and (-3,-1)∩(-5,5) has length 2, giving "YES". `"YES"` iff that length is a prime, otherwise `"NO"`; no intersection, length 0 or length 1 gives `"NO"`.
* **Output.** The exact uppercase strings.

### P128 prod_signs(arr) — 165 cases
* **Valid inputs.** Lists of ints, including zeros and negatives, values up to ±10⁶ and 10¹⁵.
* **Expected result.** `[]` gives `None` (only `None` is accepted). Otherwise the result is (sum of |x|) × (product of signs). Any real number with exactly that value is accepted; the statement's own examples compare with `==`, so a float such as `-9.0` passes.

### P135 can_arrange(arr) — 183 cases
* **Valid inputs.** Lists of **distinct** ints with 0–20 elements, plus one with 2000 elements. Covered: sorted, nearly sorted and random lists, values up to ±10⁶, and the empty list, which gives -1.
* **Expected result.** The largest i ≥ 1 with `arr[i] < arr[i-1]`, else -1.

## 4. Testing done

`selftest/subs.py` holds 120+ hand-written submissions: several correct variants per task, typical wrong variants per task, and hostile programs. The hostile programs cover:
* infinite loops at import time and inside the call;
* print spam;
* `sys.exit` and `os._exit`;
* `input()`;
* a 16 GiB allocation;
* spawned background processes and non-daemon threads;
* huge or self-referencing return values;
* syntax errors and markdown fences;
* BOM/CRLF line endings;
* monkey-patching `builtins.open` and `json.dumps`.

`python3 selftest/run.py` checks that every verdict matches the intended one. `python3 selftest/check_data.py` checks properties of the generated data:
* P032 inputs are valid;
* P000 has no accidental near-ties;
* P124 strict and lenient readings agree on every input;
* each input domain stays within the stated constraints;
* YES/NO and True/False answers are reasonably balanced.

The numpy-scalar return path was checked with a stub `numpy` module, because numpy is not installed on the build machine. All runs: 0 mismatches.
