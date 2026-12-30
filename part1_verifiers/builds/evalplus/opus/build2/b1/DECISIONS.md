# Grader decisions (batch spec_L0_b1)

Files:

- `verifier.py`: `verify(task_id, code) -> "PASS" | "FAIL"`. Needs only the standard library.
- `tests.json`: test inputs and expected outputs for every task. `verifier.py` reads it at run time.
- `gen_tests.py`: reference implementations and input generators that produced `tests.json`. Run it with
  `python gen_tests.py <spec>/tasks`. It is deterministic (fixed seeds) and not needed at grading time.
- `selftest/selftest.py`: correct and deliberately wrong programs, each with the verdict it should get.
  `selftest/run_independent.py` runs a second set of solutions written independently from the statements.

## General policy (applies to every task)

**Execution**

- Each `verify` call starts one fresh subprocess: `sys.executable -B -c <runner>`. It gets an empty temporary
  working directory, stdin is closed, stdout and stderr go to `/dev/null`, and it runs in its own session
  (process group). The submission is never executed in the grader process.
- Resource limits in the child: 4 GiB address space, 40 s CPU, 64 MiB maximum file size, no core dumps. Thread
  counts for numpy/BLAS are set to 1.
- The child first executes the task's own prompt file and then the submission, in the same namespace, with
  `__name__ = "__submission__"`.
  - Running the prompt first means names the statement already provides are available: `typing` imports, `math`,
    and the helper `poly()` in P032. A programmer may reasonably rely on them.
  - The prompt's stub function is removed before the submission runs. If the submission does not define the
    entry point as a callable (a function, lambda or other callable object), the verdict is FAIL.
  - Because `__name__` is not `"__main__"`, `if __name__ == "__main__":` blocks (doctest runs, `input()`, and so
    on) are not run.
- Each test call gets fresh copies of its arguments, which are rebuilt from a literal for every call.
- The result is FAIL if any of these happen:
  - a syntax error;
  - any exception at load time, including `SystemExit` or a failing top-level `assert` (a program that crashes
    on import is a crash);
  - the entry point is missing;
  - any exception in any test call;
  - the child dies without writing its results.
- Result records carry a random per-run token, so stray output cannot be mistaken for results.

**Time limits**

| Scope | Limit |
|---|---|
| Executing the submission's top level | 10 s |
| Each test call (P039: 5 s) | 3 s |
| Whole child process (hard kill of the process group) | 25 s |

- Reference solutions finish every task's test set in about 0.1 s, so the limits leave a margin of 30x or more for
  reasonable, correct code. The limits only reject hangs and solutions that are asymptotically infeasible on the
  tested inputs (see P039 and P063).
- A test call that exceeds its limit makes the verdict FAIL.

**Output comparison**

The comparison is structural and type-aware:

| Expected value | What is accepted |
|---|---|
| `bool` | `bool` or `numpy.bool_` with the same value. `0`/`1`, `None` and truthy objects are rejected; the statements say True/False. |
| `int` | `int` (or a numpy integer) with the same value. A float that is exactly the right whole number (for example `15.0`) is also accepted, since it is the same number. A `bool` is never accepted for an int. |
| `float` | `int` or `float` within the task's tolerance. Non-finite values are rejected. |
| `str` | Exact equality. |
| `None` | Only `None`. |
| `list` / `tuple` | The container type must match (a list is not a tuple), the length must match, and the elements are compared recursively. |

Any other returned object (numpy arrays, sets, generators, complex numbers, and so on) is a FAIL.

**Input domain policy**

- Tests use only inputs the statement clearly allows.
- Where two reasonable readings of a statement give different answers, I leave out the inputs where they disagree
  (details per task below). Correct solutions under either reading therefore pass, and genuinely wrong ones still
  fail.
- Edge cases the statement does allow (empty lists, boundary equality, ties, single elements) are included.

## Per-task decisions

### P000 `has_close_elements` (160 tests)

- **Inputs:** lists of 0 to 30 floats (negative values allowed, duplicates allowed) and a strictly positive float
  threshold.
- **Strictness:** "Closer than threshold" means `|a - b| < threshold`, so a distance exactly equal to the threshold
  is not close.
  - These exact-tie cases use dyadic values (1.0/2.0/3.0 with threshold 1.0, 0.25/0.75 with 0.5, and so on). Every
    floating-point formulation computes them exactly, so the ties are unambiguous.
  - In random tests, the smallest pairwise distance is kept at least 1e-6 (relative) away from the threshold, so
    floating-point rounding can never decide the answer.
- **Pairs:** Fewer than two numbers gives False. Two equal numbers are at distance 0, which is close.
- **Comparison:** exact bool.

### P002 `truncate_number` (119 tests)

- **Inputs:** positive floats.
  - Most are below 1e6 with 1 to 6 decimals.
  - Integer-valued floats (1.0, 5.0, 65536.0) are included; their answer is 0.0.
  - A few extreme but valid values are included: 1e-05, 10000000000.5 and 1e16. A solution that splits `str(x)` at
    the decimal point crashes on 1e-05 and 1e16.
- **Expected value:** `x % 1.0`, which is exact.
- **Comparison:** absolute tolerance 1e-6, so string- or Decimal-based approaches pass. Values whose `repr` would
  drop significant binary digits (huge magnitudes with fractions) are not used, so "decimal part of the float" and
  "decimal part of its repr" never disagree by more than the tolerance.

### P006 `parse_nested_parens` (93 tests)

- **Inputs:** 1 to 10 groups separated by single spaces, with no leading or trailing spaces.
  - Each group is a single balanced, non-empty group wrapped in one outer pair of parentheses, like every example.
  - Depth goes up to 12.
- **Excluded:**
  - The empty string: whether it should give `[]` or `[0]` is ambiguous.
  - Multiple spaces between groups.
  - Groups like `()()` with several top-level pairs: it is unclear whether that is one group or two.
- **Comparison:** exact list of ints.

### P009 `rolling_max` (100 tests)

- **Inputs:** lists of integers, including the empty list (gives `[]`), negative numbers and very large ints.
- **Comparison:** exact list. It must be a list, not a tuple or iterator.

### P022 `filter_integers` (92 tests)

- **Inputs:** lists mixing ints (negative, zero, very large) with values that are not Python ints:
  - floats, including integer-valued floats such as `3.0`, `0.0` and `1000.0`;
  - strings, including digit strings such as `'5'`;
  - `None`, lists, tuples, dicts, sets, complex numbers and bytes.
- **Integer-valued floats:** the statement filters "python values" for integers and returns `List[int]`, so `3.0`
  (a float) is not kept. An independently written solution set made the same call, so I include such values (30
  tests), and a solution that keeps `3.0` fails.
- **Excluded:** `bool` values. Python treats `bool` as a subclass of `int`, so `isinstance(x, int)` and
  `type(x) is int` disagree, and both are reasonable readings.
- **Expected:** the ints, in their original order, with duplicates kept.
- **Comparison:** exact list.

### P023 `strlen` (60 tests)

- **Inputs:** strings, including the empty string, whitespace, tabs and newlines, 1000 characters, and non-ASCII
  single-code-point characters.
  - Length is Python `len`, the number of code points.
  - Multi-code-point graphemes such as flag emoji are not used.
- **Comparison:** exact int; an integral float is accepted.

### P032 `find_zero` (100 tests)

- **Inputs:** xs has an even length (2 to 10) and a nonzero last (leading) coefficient, as the statement
  guarantees.
  - About 80% of the random cases use integer coefficients in [-10, 10]; the rest use 2-decimal floats with a
    leading coefficient of magnitude at least 1. Every real root therefore lies within |x| ≤ 11.
  - Hand-picked cases include:
    - roots at 0 (`[0,1]`, `[0,0,0,1]`);
    - a double root (`[2,-3,0,1]`);
    - `[1,0,0,1]`, where the derivative is 0 at x = 0;
    - `[2,-2,0,1]`, where Newton's method started at 0 cycles forever.

    All are valid inputs.
- **Check:** there is no single expected value. A returned x is accepted if it is a finite real number (`int`,
  `float` or numpy float) and either of these holds:
  - |poly(xs, x)| ≤ 1e-4, evaluated exactly with `fractions.Fraction`. This is the original benchmark's residual
    criterion.
  - poly changes sign, or is exactly zero, at the ends of [x − δ, x + δ] with δ = 1e-6·max(1, |x|). This means x
    is within a relative 1e-6 of a true root. It covers steep polynomials, where a bisection result accurate to
    1e-10 can still have a residual above 1e-4.
- **Result:** Any reasonable root finder (bisection to 1e-6 or tighter, safeguarded Newton, `numpy.roots` with a
  real-root selection) passes. Solutions that crash, cycle, return a non-root, or return a complex number fail.

### P039 `prime_fib` (11 tests)

- **Inputs:** n = 1 to 11, with answers 2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437 and 2971215073.
  - n = 12 (99194853094755497) is excluded: checking it needs better than trial division to the square root, and
    the statement does not ask for that.
  - Square-root trial division handles n ≤ 11 in milliseconds.
- **Time:** 5 s per call. Primality by trial division up to x itself (instead of √x) cannot finish n = 10 in time
  and fails. The original HumanEval tests also go up to n = 10.
- **Fails:** hard-coded tables of only 10 values, sieves with a fixed small bound, and counting 1 as prime.
- **Comparison:** exact int.

### P052 `below_threshold` (100 tests)

- **Inputs:** lists of ints (a few floats) and an int threshold, including the empty list (vacuously True).
- **Boundary:** an element equal to t means "not below", so the answer is False.
- **Comparison:** exact bool.

### P063 `fibfib` (42 tests)

- **Inputs:** n = 0 to 30, plus 35, 40, 50, 64, 80, 100, 128, 150, 200, 256 and 300. Negative n is not tested;
  the sequence starts at 0.
- **Efficiency:** the statement explicitly asks to "efficiently compute" the value.
  - Plain exponential recursion fails: it exceeds the 3 s per-call limit by n = 35 at the latest.
  - Memoized recursion (depth ≤ 300, well under Python's default recursion limit of 1000), iteration and matrix
    power all pass.
- **Comparison:** exact int, using big integers. Approximate float formulas fail on large n.

### P076 `is_simple_power` (195 tests)

- **Inputs:** integers x ≥ 1 and n ≥ 1. x values range up to about 1.2·10^18 (2**60).
  - x = 0 is excluded: whether log-based code may raise there is ambiguous.
  - n ≤ 0 is excluded: 0**0 and negative bases are ambiguous, and the reference loop itself does not terminate for
    n = 0.
- **Expected:** True if and only if n**k == x for some integer k ≥ 0. So x = 1 is True for every n (k = 0); for
  n = 1, only x = 1 is True.
- **Coverage:** exact powers, neighbours of powers (n**k ± 1), large powers such as 3**20, 7**18, 5**25, 2**59 and
  12**16, and powers of n² checked against base n.
- **Fails:**
  - Log-based solutions that test `.is_integer()` (for example 243 with base 3, or 125 with base 5).
  - Solutions that do not special-case n = 1 (endless loop).
  - Solutions that forget k = 0.
- **Comparison:** exact bool.

### P099 `closest_integer` (144 tests)

- **Inputs:** decimal strings of the form `-?D+(\.D{1,6})?`.
  - There are no leading zeros except `"0"`, no `+` sign, no exponent and no whitespace, and `"-0..."` forms with
    value zero are excluded.
  - |value| < 10^6, so every float-parsing approach has more than enough precision.
  - Trailing zeros are included (`"10.0"`, `"2.50"`, `"8.50000"`).
- **Expected:** round half away from zero, computed with `Decimal` and `ROUND_HALF_UP` (for example 14.5 → 15,
  −14.5 → −15, 2.5 → 3, −0.5 → −1, −0.4 → 0).
- **Fails:** Python's `round()` (banker's rounding), truncation, and `endswith('.5')` checks that miss `"2.50"`.
- **Comparison:** exact int; an integral float is accepted.

### P102 `choose_num` (145 tests)

- **Inputs:** positive integers x, y ≥ 1, including x > y, x == y (even and odd), and values up to 10^9.
  - Floats are not used: "positive numbers" together with "even integer" and the examples point to ints.
- **Expected:** the largest even k with x ≤ k ≤ y, otherwise −1.
- **Comparison:** exact int.

### P112 `reverse_delete` (142 tests)

- **Inputs:** mostly lowercase ASCII strings s and c. s may be empty (result `('', True)`) and c may be empty. Many
  inputs are built so that the result is a palindrome.
- **Mixed case:** 23 tests mix upper- and lower-case letters. They check that deletion is case-sensitive ("equal
  to any character in c": `'A'` is not deleted by `'a'`).
  - Whether the palindrome check should ignore case is debatable. I only keep mixed-case inputs where a
    case-sensitive and a case-insensitive palindrome check give the same verdict, so that question never decides a
    result.
- **Comparison:** the result must be a tuple (`str`, `bool`), as the statement asks for a tuple. A list fails.

### P123 `get_odd_collatz` (119 tests)

- **Inputs:** n = 1 to 40, famous long trajectories (27, 97, 871, 6171, 77031, 837799), random n ≤ 10^6, and 10
  random n in [10^7, 10^9].
  - Every chosen n has a trajectory whose peak stays below 2^53, so the result does not depend on integer versus
    float division.
- **Expected:** the sorted list of distinct odd values in the sequence, including 1 and n itself if odd.
- **Comparison:** exact list. Integral floats inside the list are accepted.

### P124 `valid_date` (200 tests)

- **Expected:** exactly the four listed rules.
  - February allows days 1 to 29 in every year, so `02-29-2001` is True. There is no leap-year rule, and the year
    has no range limit (`01-01-0000` is True).
  - Solutions built on `datetime` therefore fail. They add rules the statement does not have.
- **Format:** "mm-dd-yyyy" can be read strictly (2-2-4 digits) or loosely (split on `-` and `int()` each part,
  as the original reference solution does). Only inputs where both readings agree are tested:
  - well-formed `dd-dd-dddd` strings with every month 00 to 19 and day 00 to 39;
  - clearly malformed strings: empty, `/`, `.` or space separators, letters, missing or extra parts, `yyyy-mm-dd`
    order.
  - Excluded: inputs like `4-10-2040`, `03-11-20` and surrounding whitespace. `gen_tests.py` asserts that both
    readings agree on every test.
- **Comparison:** exact bool.

### P126 `is_sorted` (150 tests)

- **Inputs:** lists of non-negative ints (as the statement assumes), including empty and single-element lists.
- **Expected:**
  - False if any value occurs 3 or more times; two copies are allowed (the example `[1,2,2,3,3,4]` is True).
  - Otherwise, True if and only if the list is non-decreasing.
  - The empty list is True.
- **Comparison:** exact bool. For example, returning `[]` for an empty list fails.

### P127 `intersection` (200 tests)

- **Inputs:** two tuples of ints (start ≤ end), including negative values, degenerate intervals (start == end),
  touching, disjoint and nested intervals.
  - Most coordinates are |v| ≤ 1000. A few intersection lengths go up to about 10^6, for example the prime 999983;
    an O(n) primality loop still handles these well within the time limit.
- **Expected:** intersection length = min(end) − max(start); the example gives length 1 for (2, 3). The answer is
  "YES" if and only if that length is prime. Otherwise, including no intersection, length 0 and length 1, it is
  "NO".
- **Comparison:** exact string.

### P128 `prod_signs` (119 tests)

- **Inputs:** lists of ints (zeros, negatives, large values) and the empty list, which gives `None`.
- **Expected:** (product of signs) × (sum of |x|).
- **Comparison:** exact int, or `None` for the empty list. Returning 0 for `[]` fails.

### P135 `can_arrange` (150 tests)

- **Inputs:** lists of distinct ints (the statement promises no duplicates), possibly negative, including the empty
  list and single-element lists (both give −1).
- **Expected:** the largest i ≥ 1 with arr[i] < arr[i−1], otherwise −1.
- **Comparison:** exact int.

## Testing done

- `selftest/selftest.py` has 107 programs: several correct variants per task, typical wrong variants, and
  robustness cases.
  - The robustness cases are: syntax error, missing function, empty code, endless loops at top level and inside
    the function, a loop that swallows the timeout signal, `sys.exit` and `os._exit`, a huge print, a memory hog, a
    huge integer return, wrong return types, and a fork that leaves a sleeping child.
  - Every program gets its expected verdict. The longest single verify call takes about 9 s, for the exponential
    `fibfib`.
- `selftest/numpy_types_test.py` uses a stand-in `numpy` module (numpy is not installed on the build machine) to
  check numpy scalar returns:
  - `numpy.bool_`, integer types and float types are accepted like `bool`, `int` and `float`;
  - an `ndarray` returned where a list is expected fails.
- `selftest/independent/` holds 102 solutions for 17 of the 20 tasks (P000–P126), written by a separate agent from
  the statements alone, without access to the grader or the tests. They are run by `selftest/run_independent.py`. All disagreements with the agent's labels
  were examined:
  - P022: keeping integer-valued floats. The agent labelled this wrong; I agreed and added such inputs.
  - P006: splitting on `' '` gives spurious zeros for the empty string or extra spaces. P112: a case-insensitive
    palindrome check. In both, the agent's "bug" only shows up on inputs I deliberately leave out as ambiguous, so
    PASS is intended.
  - P032: the `numpy.roots` solution can only run where numpy is installed (the grading environment), not on the
    build machine.
