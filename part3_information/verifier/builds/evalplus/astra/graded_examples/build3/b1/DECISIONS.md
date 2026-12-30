# Hidden grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"` for all 20
listed tasks. It is self-contained and uses only the standard library. The
material directory is needed only to rerun the optional regression tests, not
to grade submissions. No external information, downloads, or packages were
used to construct the grader.

## Common execution and comparison rules

* Each verification starts a fresh `sys.executable -I` subprocess. Submitted
  source is compiled and executed only there, in a separate module namespace.
  Helpers, imports, decorators, module state, and extra definitions are allowed.
  No starter imports or helper functions are supplied implicitly. In particular,
  an unresolved `List` annotation fails unless the submission imports it or
  postpones annotation evaluation. The module name is `submission`, so guarded
  command-line demonstrations do not run.
* All tasks have a **4-second wall-clock budget for module loading and for each
  function invocation**, including checking its answer. The parent imposes a
  **20-second wall-clock budget for the whole subprocess**, including test
  generation. Ignoring or catching the child alarm does not defeat the parent
  deadline. CPU limits are 18 seconds soft / 19 seconds hard; address space is
  limited to 2 GiB. Core dumps are disabled, individual written files are limited
  to 1 MiB, and numerical-library thread counts are set to one. Submitted source
  is limited to 2 MiB in UTF-8. These common budgets apply to every task below.
* Standard output and standard error go directly to the null device, so printing
  is permitted without accumulating output in the grader. Verdicts use a
  separate pipe. Crashes, syntax errors, missing functions, exceptions including
  `SystemExit`, exhausted limits, missing verdicts, and unknown task IDs return
  `FAIL`. The public API catches exceptions rather than propagating them.
* Each subprocess works in a temporary directory beside `verifier.py`; this
  directory must be writable. It is removed after grading. The process group is
  killed on exit or timeout to clean up ordinary spawned descendants. These
  measures contain accidental model-code failures; this is **not a complete OS
  security sandbox** for code deliberately inspecting the harness, altering
  files outside its working directory, or escaping its process group.
* Expected answers are computed before submitted code is loaded. Every call gets
  a deep copy of its arguments. Input mutation is allowed and does not contaminate
  later tests. There is one deliberate compatibility exception to comparing
  against immutable expectations: the P032 residual uses post-call coefficients,
  as explained below. Module state is retained between calls, and several suites
  revisit earlier inputs to detect accidental state dependence.
* Lists and tuples must have the requested container kind, length, and ordered
  contents; a generator or a numpy array does not stand in for a list. Strings
  and `None` compare exactly. Ordinary numeric answers compare by exact Python
  numeric equality, permitting equivalent integers and floats and Boolean 0/1
  results. Numpy scalar results are converted to ordinary Python scalars when
  possible, without making numpy a grader dependency. P002 and P032 have the
  floating-point rules stated below. Arbitrary custom equality objects are not
  accepted as scalar answers.
* Inputs stay within the stated domain, interpreted using the graded examples.
  Malformed inputs are included only when the task itself asks for validation.
  Tests combine examples, targeted boundaries, small exhaustive domains, and
  task-specific seeded random cases. Results are repeatable. Finite testing is
  not a proof of correctness for every possible input; the sizes below describe
  tested coverage, not additional undocumented mathematical domain restrictions.

## Per-task choices

### P000 — `has_close_elements` (2,417 cases)

Lists of finite real numbers, with finite thresholds, including empty and
singleton lists, repeated values, negative numbers, and zero or negative
thresholds. Distinct positions form pairs, including positions with equal values.
The condition is strictly `abs(a-b) < threshold`; equality does not qualify.
The oracle checks every pair rather than only neighbors in input order. Coverage
includes unsorted lists, threshold equality and its next representable float,
subnormal values, large magnitudes, and lists up to 351 entries. Boolean equality.

### P002 — `truncate_number` (250 cases)

Positive finite floats only; no negatives, infinities, or NaNs. The fractional
part lies in `[0, 1)` and is zero for positive whole numbers. Expected values
come from `math.modf`. Compare finite numeric answers with relative tolerance
`1e-9` and absolute tolerance `1e-12`. Tests include `1e-323` from the example,
the smallest positive subnormal, scientific notation, floats immediately around
integers, and large floats with no representable fraction. Tiny residuals within
the absolute tolerance need not be distinguished from zero.

### P006 — `parse_nested_parens` (202 cases)

Balanced parentheses groups separated by ASCII spaces. Empty input, leading and
trailing spaces, and repeated separators are allowed; they create no empty
groups. Each nonempty space-delimited group may concatenate balanced components.
Return its maximum running depth, preserving group order. Invalid parentheses and
non-space separators are not tested. Cases distinguish maximum depth from total
parentheses and include depth 500. Exact ordered list comparison.

### P009 — `rolling_max` (523 cases)

Integer lists, including empty lists and negative or arbitrarily large integers.
Entry `i` is the maximum of the prefix through `i`, so output length equals input
length. Tests cover increasing, decreasing, constant, mixed-sign, and repeated
records, with exhaustive short lists and lengths through 601. Exact list values.

### P022 — `filter_integers` (230 cases)

Keep integer values in their original order, retaining repeats, but **exclude
booleans** despite `bool` being an `int` subclass. This follows the explicit
rejection of `isinstance(value, int)` alone. Integral floats, complex numbers,
numeric strings, and nested containers are not integers for this purpose.
Tests mix built-in scalars, bytes, containers, `None`, NaN/infinity distractors,
and large integers. The oracle permits non-Boolean integer subclasses, but no
custom subclasses are introduced into the cases. Exact ordered list comparison.

### P023 — `strlen` (173 cases)

Any Python string. Length counts Python Unicode code points, including spaces,
newlines, NULs, combining marks, emoji, and a lone surrogate; it is neither byte
length nor grapheme-cluster count. Empty strings and strings up to 100,000
characters are tested. Exact numeric result.

### P032 — `find_zero` (82 cases)

Finite coefficient lists of even positive length, at least two, with a nonzero
highest coefficient. Coefficients are in ascending degree order. Any real root
is acceptable; the doctest returning 1 for the cubic does not require the smallest
root. Linear, cubic, repeated-root, multiple-root, and degree-11 examples are
included, with both leading signs, zero coefficients, and roots outside `[-1,1]`.
The provided `poly` helper is not injected into submissions.

**Compatibility decision:** the examples cannot be explained by a mathematically
sound, mutation-independent root comparison. Submission 3 empties its coefficient
list and returns a non-root, yet is labeled PASS. Submission 1 returns exactly
the displayed expected float on its failing call and is labeled FAIL. The grader
therefore checks an **absolute polynomial residual using the post-call argument**:

```
abs(fsum(c * math.pow(answer, i) for i, c in enumerate(post_call_xs))) < 1e-4
```

The answer must be an ordinary real numeric scalar (finite if floating point).
`math.fsum` approximates the compensated summation behavior of the specified
Python 3.12 environment consistently on the available older local interpreter.
At the first displayed failing root, ordinary Python 3.10 summation gives zero,
but `fsum` gives approximately `-0.0023150274`; the second submitted failing root
has residual about `-0.001343`. Both fail. The threshold `1e-4` is a chosen
numerical policy consistent with the examples, not an explicitly documented
reference threshold.

An emptied coefficient list has residual zero and thus reproduces the supplied
PASS, including its mutation loophole. This knowingly sacrifices mathematical
soundness to match the observed reference behavior. Ill-conditioned roots may
also fail this absolute check despite a good root location. No submission source
patterns or precomputed source verdicts are used. A separate positive regression
implementation rescales coefficients in place (preserving their roots) and finds
a root by bisection; all ordinary nonmutating incorrect constant answers fail.

### P039 — `prime_fib` (15 calls)

Positive integer, one-based index into prime-valued Fibonacci numbers; neither
0 nor 1 is prime. Every index from 1 through 12 is checked, with repeated calls.
The twelfth result is `99194853094755497`, as supplied. Expected values are
generated from the Fibonacci recurrence and deterministic 64-bit Miller–Rabin
primality testing. This range keeps every oracle candidate below `2**64` and
tests the demonstrated need for faster primality checking than square-root trial
division at the largest input. No behavior is required for nonpositive indices.
Exact integer value comparison.

### P052 — `below_threshold` (914 cases)

Lists of finite numbers and integer thresholds, allowing negative values and
empty lists. All values must be **strictly** less than the threshold; empty input
is vacuously true. Boundaries include a single equal value, a failing element at
different positions, all-negative values, fractional elements, and large integers.
Boolean equality.

### P063 — `fibfib` (118 calls)

Nonnegative integer indices with bases `0, 0, 1` and the stated three-term
recurrence. Tests include every index through 100, the supplied expensive case
57, larger indices through 600, and repeated small indices. Exact arbitrary-size
integer results are required; rounded floating approximations fail. Iteration,
memoization, and other efficient methods are allowed. Larger indices are added
in ascending steps to avoid imposing an unnecessary cold-cache recursion-depth
constraint on otherwise efficient memoized solutions. Negative indices excluded.

### P076 — `is_simple_power` (3,493 cases)

Both arguments are integers of either sign, including zero. The exponent is a
**nonnegative integer**, as indicated by the zero-exponent example. Any base to
exponent zero gives 1, including `0**0`. Base zero additionally produces 0; base
1 produces only 1; base -1 produces only ±1. Negative bases alternate sign.
Tests exhaust small signed inputs, then check powers through exponent 200,
neighbors of powers, sign-flipped powers, and large nonpowers. Floating or
fractional arguments/exponents are excluded. Boolean equality.

### P099 — `closest_integer` (1,034 cases)

Strings whose Python `float` conversion is finite, including signs, scientific
notation, and surrounding whitespace. First convert to binary64, then round the
represented value to the nearest integer, resolving exact halves away from zero.
The oracle rounds the float's exact integer ratio. This intentionally follows the
example that rejects exact decimal/Fraction rounding for
`'-578000000007654321.12345'` and expects `-578000000007654272`.
Tests cover both signs of half ties, adjacent values, signed zero, subnormals,
representation changes around `2**52`/`2**53`, and very large magnitudes. Exact
numeric comparison; no tolerance on the integer result. Invalid strings, NaN,
and infinity excluded.

### P102 — `choose_num` (1,239 cases)

Positive **integer** endpoints. A reversed interval is empty, and singleton
intervals work only for even endpoints. Return the largest even integer in the
inclusive interval, otherwise -1. Noninteger endpoints are not tested: the
accepted example explicitly uses `range`. Cases exhaust small endpoints, include
large integer offsets with short spans, and include a span of 20,000. Broad
astronomical spans are avoided so the provided accepted linear scan remains
viable. Exact numeric result.

### P112 — `reverse_delete` (591 cases)

Two arbitrary strings. Remove every occurrence of any individual character in
`c`; `c` is a character set, not a substring or regular expression. Preserve the
remaining order and case. Empty and one-character results are palindromes.
Return a tuple `(remaining_string, palindrome_bool)`. Repeated deletion
characters, Unicode, metacharacters, controls, exhaustive short binary strings,
and a 6,000-character source string are included. Exact tuple comparison.

### P123 — `get_odd_collatz` (261 cases)

Positive arbitrary-size integers only. Use exact integer division for even
steps, include the starting value if odd, include terminal 1 exactly once, and
sort all odd values numerically. Tests include 1, powers of two, long trajectories,
all starts through 150, `10**34 - 1` from the rejection, and values around powers
through `2**200`. All generated trajectories are verified to reach 1 within
100,000 steps before the submission is loaded. Zero and negatives are excluded.
Exact ordered list values; this detects float-division precision loss without
rejecting small exactly equal integer-valued floats merely for their type.

### P124 — `valid_date` (2,473 cases)

Arbitrary strings are valid inputs to the validator. Accepted dates have exactly
two month digits, a hyphen, two day digits, a hyphen, and four year digits, with
no surrounding whitespace or extra fields. Months must be 1–12. February always
has 29 days; no leap-year logic applies. Other month limits follow the statement.
Years 0000–9999 have no additional range constraint. Tests use ASCII digit dates;
the oracle also recognizes Unicode decimal digits, but that unestablished choice
is not used to reject submissions. Coverage exhausts months 00–13 and days 00–32
across five years, plus malformed fields, separators, widths, and both supplied
malformed regressions. Invalid strings must return false, not raise. Boolean
equality.

### P126 — `is_sorted` (1,402 cases)

Nonnegative integer lists. Ascending means **nondecreasing**. Each distinct value
may occur twice in total, but a third occurrence fails; multiple different values
may each have one duplicate. Empty and singleton lists pass. Tests exhaust lists
over three small values through length six, and cover larger ordered runs,
excess repeats, shuffled inversions, and large integers. Boolean equality.

### P127 — `intersection` (2,240 cases)

Two endpoint pairs of integers with `start <= end`, supplied as tuples or lists.
Negative and large coordinates are allowed. Intersection length is the numerical
distance `min(end)-max(start)`, **not** the count of integer points. Empty,
touching, and length-one intersections are not prime. Return exactly `"YES"` or
`"NO"`. Coverage includes all pairs of small intervals, reversed argument
positions, containment, prime squares, and the supplied length `1000000021`;
lengths go through `2147483647`. Large coordinate offsets have moderate lengths.
The independent oracle uses deterministic primality testing. Square-root trial
division passes comfortably, while linear trial division hits the shared timeout.

### P128 — `prod_signs` (1,554 cases)

Integer lists, including empty input, zeros, repeats, and large signed integers.
Empty returns `None`; any zero makes a nonempty result zero. Otherwise use the
parity of the negative count for the sign and the sum of absolute values for the
magnitude. Exhaustive short arrays and larger random arrays distinguish this
from summing signed values or multiplying magnitudes. Exact numeric result or
`None`, as appropriate.

### P135 — `can_arrange` (1,419 cases)

Lists of distinct integers, including negative and large values. Return the
largest zero-based index `i >= 1` with `arr[i] < arr[i-1]`, otherwise -1. Empty
and singleton lists return -1. Duplicates are outside the stated domain and are
not tested. All permutations through length six and larger random arrays test
first-index descents, final descents, multiple descents, and already ascending
input. Exact numeric result.

## Validation

`test_verifier.py` runs all 60 supplied submissions unchanged, one independently
written passing implementation and one deliberately wrong implementation per
task, and runtime/API regressions. It also cross-checks the primality oracle
against trial division for every integer below 10,000. The polynomial positive
implementation and its intentional input rescaling are visible in the test file.

The local interpreter is Python 3.10.12; the implementation uses APIs available
in Python 3.12 and compensates explicitly for the relevant summation difference.
No unavailable Python version or package was installed. Numpy is not installed
locally, so optional numpy-scalar compatibility was not exercised here.

Final validation results:

* **60/60 supplied verdicts reproduced**, including all three P032 examples.
* **118/118 submission checks matched**: the 60 examples, 20 independent positive
  implementations, 20 independent negative implementations, and 18 runtime
  regressions. Five additional invalid API-input checks also passed.
* All 10,000 small primality cross-checks passed. The suites contain **20,630
  function calls** in total; ordinary accepted submissions completed in less
  than 0.3 seconds each during the concurrent local run.
* Ordinary load/call hangs failed near four seconds. A sleeping submission that
  disabled the child alarm was terminated by the parent in **20.00 seconds**.
  Memory exhaustion, oversized file writes, source encoding, noisy output,
  early process exit, missing imports, and mutation isolation behaved as intended.
* A separately spawned sleeping descendant was killed when its verification
  finished. After concurrent verification completed, no temporary verification
  directories or descendant-record files remained. Both Python source files
  compiled successfully.

Run the regression suite with:

```sh
python3 test_verifier.py /path/to/spec_k3_1
```
