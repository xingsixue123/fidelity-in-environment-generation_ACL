# Grader decisions

`verifier.py` exposes `verify(task_id, code)` and returns only `"PASS"` or
`"FAIL"`. It is self-contained and uses the standard library. The sources for
the behavior are the supplied README and twenty task statements; the explicitly
provided reference programs were also used as validation fixtures. No external
sources, downloads, or installed packages were used.

## Execution and comparison rules

- A fresh `sys.executable -I` subprocess executes each submission as an imported
  module. Helpers, imports, decorators, and module initialization are allowed.
  All cases for that call run in this one subprocess. Submitted code is never
  executed or imported into the verifier process.
- Every task has the same limits: **10 seconds wall time**, **8 seconds CPU
  time** with a 9-second hard CPU limit, and **1.5 GiB virtual memory**. The child
  also has a 16 MiB file-size limit, 128 open-file limit, and disabled core dumps.
  Numerical library thread counts are set to one. Cleanup waits are bounded;
  ordinary calls take well below a second locally, and timeout calls take about
  8–10 seconds. These limits allow straightforward implementations, including
  trial division for the tested prime Fibonacci numbers.
- Each child gets a temporary working directory. Its process group is killed
  after completion or timeout, including ordinary descendants. Standard output
  and standard error go to `/dev/null`, so printing is harmless and cannot
  masquerade as a verdict. Results travel through a separate, parent-created,
  anonymous file descriptor. The parent reads at most 8 MB and compares the
  returned values against its own expected answers.
- Syntax errors, missing/noncallable functions, exceptions including
  `SystemExit`, premature exit, invalid result types, timeouts, malformed
  responses, and resource failures produce `FAIL`. Invalid task IDs or API
  argument types also produce `FAIL`. The API catches exceptions rather than
  propagating them. Source is limited to 1,000,000 UTF-8 bytes. Serialized returns
  are limited to 100,000 nodes per call, depth 32, and strings of 1,000,000
  characters; correct answers for these cases are far smaller.
- Inputs and results use a typed JSON protocol, never untrusted pickle.
  Inputs are independently reconstructed for each case, preserving tuple,
  list, set, dictionary, bytes, and complex input types where relevant. Input
  mutation is permitted. Repeated cases near the end check accidental retained
  state; legitimate memoization is allowed.
- Booleans must be boolean results, not integer `0`/`1`. Integer results must
  be integral values, not strings or floats. Requested lists and tuples retain
  their distinct types. Strings, list ordering, multiplicity, and `None` are
  compared exactly. Numeric scalar subclasses, including NumPy integer/float
  scalars and NumPy booleans, are normalized. Lists are not interchangeable with
  arrays, generators, or tuples. Finite `Decimal` and `Fraction` values are also
  accepted where real-valued results are allowed. NaN and infinity fail.
- All tests are deterministic. Each task combines fixed examples and boundaries
  with exhaustive small domains and/or a privately seeded local random
  generator. There are **12,440 cases** across the twenty task suites, including
  repeated state checks. A finite suite cannot prove correctness on every input
  or defeat a program deliberately hardcoded to its cases. Process isolation
  and resource limits handle model-code failures; they are not an OS security
  sandbox against deliberately hostile system calls.

## Task-specific choices

### P000 — `has_close_elements` (684 cases)

Inputs are lists of finite real numbers and finite thresholds. The comparison
is strictly `abs(a-b) < threshold` between **distinct positions**. Equal values
at different positions qualify for positive thresholds; an empty or singleton
list, or a nonpositive threshold, returns false. Tests include negatives,
unsorted lists, duplicate zeros, exact equality to a threshold, adjacent
representable thresholds, all small lists over a three-value alphabet, and
longer separated values. The oracle sorts a copy and checks adjacent gaps.
The result is an exact boolean.

### P002 — `truncate_number` (275 cases)

The domain is positive finite Python floats. Return `number - floor(number)`;
an integral input has fractional part zero despite the docstring's informal
word “smaller.” Zero, negatives, and nonfinite inputs are not tested. Cases
cover numbers below one, large integral floats, subnormals, fractional binary
values, and immediate floating-point neighbors of integers. A finite numeric
answer must be in `[0, 1)` and match with relative tolerance `1e-10` and absolute
tolerance `1e-12`. This permits normal floating arithmetic without permitting
rounding ordinary fractions to a few decimal places.

### P006 — `parse_nested_parens` (275 cases)

Each nonempty group is a balanced parenthesis word. Groups use ASCII space
separators; repeated, leading, and trailing spaces are allowed. Empty/all-space
input represents no groups and returns `[]`. A group may contain several
consecutive balanced components, such as `()()`. Unbalanced groups and unrelated
characters are outside the tested domain. Expected depths are exact prefix-sum
maxima. Cases enumerate balanced words through five pairs, combine groups,
and include nesting depth 200. Return an exact list of integers in group order.

### P009 — `rolling_max` (522 cases)

Lists of Python integers, including negatives, zeros, duplicates, arbitrary-size
integers, and the empty list, are valid. Return one maximum per nonempty prefix;
empty input returns `[]`. Exhaustive short lists, monotonic sequences, mixed
random sequences, and integers larger than float precision catch sorting,
global-maximum, and zero-initialization mistakes. List and elements are exact.

### P022 — `filter_integers` (221 cases)

Preserve the order and multiplicity of integer elements without conversion or
recursive flattening. Tests include integers, integral and nonintegral floats,
strings, bytes, complex values, `None`, nested lists, tuples, dictionaries,
sets, frozensets, and booleans. Numeric-looking nonintegers must be discarded.

The statement does not resolve Python's `bool` subclassing of `int`. Accept
either `type(x) is int` or `isinstance(x, int)` semantics, **consistently across
the whole suite**. When booleans are retained they must remain booleans. Custom
user-defined objects and integer subclasses other than booleans are not
constructed. The output must be a list. This accepts both the supplied reference
and the common subclass-aware interpretation without weakening other cases.

### P023 — `strlen` (178 cases)

Any Python string is valid. Length means Python code-point count, including
whitespace and embedded nulls, rather than encoded byte count or visual glyph
count. Cases include combining marks, emoji, joiners, isolated surrogates,
non-Latin scripts, empty strings, and strings through 20,000 characters. Return
the exact integer length.

### P032 — `find_zero` (104 cases)

Coefficients are in ascending power order, as the supplied `poly` code shows;
the repeated `xs[1]` in its prose is a typo. A valid coefficient list has even
length at least two and a nonzero final coefficient: an odd-degree real
polynomial. Finite integer and float coefficients, either leading sign, and
zero intermediate coefficients are included. The submitted helper `poly` is
not graded or used as an oracle.

Accept **any finite real root**, not just the particular root in the example.
For returned `x`, normalize coefficients by their largest absolute value, then
evaluate `p(x)` and `s(x) = sum(abs(a[i]) * abs(x)**i)` using Horner's method.
Require finite evaluations and `abs(p(x)) <= 1e-6 * max(1, s(x))`. This gives a
scale-aware residual tolerance; it intentionally tests a root property rather
than exact equality or distance to one chosen root. Complex and container
returns fail. Cases include linear polynomials, degrees through nine, negative
and zero roots, roots outside `[-1, 1]`, repeated roots, multiple distinct real
roots, random coefficients, and uniform coefficient rescaling. Mutating or
consuming the coefficient list is allowed.

### P039 — `prime_fib` (16 cases)

`n` is a positive integer and indexing starts at one: `2, 3, 5, 13, 89, ...`.
Neither zero nor one is prime. The practical tested range is `1..9`, ending at
514229, plus repeated/out-of-order calls. Larger indices are not needed to force
specialized primality algorithms beyond the statement. The oracle independently
generates Fibonacci numbers and uses exact trial division through `isqrt`.
Return the exact integer, not its Fibonacci index or its position among primes.

### P052 — `below_threshold` (673 cases)

Use finite real list elements and integer thresholds, including negative values
and large integers. Every element must be **strictly** below the threshold.
Empty lists return true by universal quantification. Tests exhaust short lists,
put equality at different positions, and vary fractional values and thresholds.
Return an exact boolean.

### P063 — `fibfib` (74 cases)

`n` is a nonnegative integer, with the specified initial values `0, 0, 1`.
Negative indices are outside the domain. Tests cover all indices `0..60` and
selected larger indices through 200, with repeats in varying order. The oracle
builds the recurrence with Python integers. Results must be exact integers;
float approximations and fixed-width overflow fail. These inputs enforce the
statement's efficiency request while permitting iteration and memoization.

### P076 — `is_simple_power` (1,320 cases)

The unspecified numeric domain is interpreted conservatively as **positive
integers `x` and `n`**, with a nonnegative integer exponent. Exponent zero is
allowed, so `x == 1` is always true, including base one. Base one otherwise
returns false. Zero, negative, fractional, and complex bases/targets are not
tested: the statement does not define their intended exponent conventions.
Tests exhaust small positive pairs and include large exact powers, neighboring
nonpowers beyond float precision, and base one. The oracle uses integer division
instead of logarithms. Return an exact boolean.

### P099 — `closest_integer` (939 cases)

Inputs are finite decimal numeric strings, including signs, leading zeros,
optional decimal points, scientific notation, and surrounding whitespace.
The mathematical rounding rule is nearest integer, with half ties away from
zero. An independent `Decimal` oracle uses `ROUND_HALF_UP`. Tested strings have
moderate precision/magnitude (at most twelve significant decimal digits); cases
deliberately avoid discrepancies caused solely by decimal values closer to a
half than binary float can distinguish. Malformed strings, NaN, and infinity
are outside the domain. Both signs, exact halves, integers, zero, and values
on either side of a half are covered. Return an exact integer.

### P102 — `choose_num` (802 cases)

The examples and integer-range operation are interpreted as positive **integer**
endpoints. Fractional endpoints are not tested. The range is inclusive; reversed
endpoints or a range containing no even integer return `-1`. Test all small
endpoint pairs, odd/even equal endpoints, reversed bounds, and large endpoints
with modest widths so a scanning implementation remains viable. Return the
exact greatest even integer that fits the bounds, or exactly `-1`.

### P112 — `reverse_delete` (411 cases)

Both inputs are Python strings. Delete every character of `s` that belongs to
the character set of `c`, case-sensitively and without regex interpretation or
Unicode normalization. Preserve surviving order. Empty and one-character
results are palindromes. Return exactly a tuple `(remaining_string, bool)`.
Tests include empty inputs, repeated removal characters, removal of all or none,
punctuation, nulls, Unicode, and exhaustive short binary strings.

### P123 — `get_odd_collatz` (318 cases)

Use positive integers, exact integer arithmetic, and stop on first reaching one.
Include the starting value if odd, and always include one. Return a numerically
sorted list of the odd trajectory values. Cases include `1..150`, powers of two,
longer trajectories, random starts through one million, and selected integers
above `2**53` to detect float division. All chosen trajectories are independently
checked to reach one within 10,000 steps. No assumption about untested Collatz
trajectories is used. Zero and negative starts are excluded. A set or a sequence
in trajectory order is not a valid output.

### P124 — `valid_date` (1,431 cases)

Inputs are strings. Valid syntax is exactly ten ASCII characters matching
`[0-9]{2}-[0-9]{2}-[0-9]{4}`: no trimming, signs, suffixes, alternate separators,
or missing zero padding. Months are `1..12`, days start at one, April/June/
September/November have 30 days, and February has **29 days in every year** as
explicitly specified. No Gregorian leap-year rule is added. Four-digit years
`0000..9999` are allowed because the statement supplies no additional year rule.
Tests exhaust months `0..13` and days `0..32` in three representative years and
include malformed strings and width boundaries. Return an exact boolean.

### P126 — `is_sorted` (1,609 cases)

Inputs are lists of nonnegative integers, as specified. “More than 1 duplicate”
means more than **two total occurrences** of a value, following the examples.
Require nondecreasing order and multiplicity at most two. Empty and singleton
lists return true. Tests exhaust short lists over four integers and include
long lists of adjacent pairs, triples, inversions, repeated distinct values,
and large integers. Return an exact boolean.

### P127 — `intersection` (1,080 cases)

Each input is a tuple of integer endpoints with `start <= end`; negatives and
zero-length intervals are valid. Intersection length is the geometric difference
`min(end1,end2) - max(start1,start2)`, **not** the count of integer points. A
disjoint pair or shared endpoint has no prime-length overlap. Two is prime;
zero and one are not. Cases exhaust small intervals in both argument orders,
test containment and disjointness, and include large coordinate offsets,
prime lengths, and composite squares. Return exactly uppercase `"YES"` or `"NO"`.

### P128 — `prod_signs` (971 cases)

Inputs are lists of integers, including zero, negatives, duplicates, large
integers, and the empty list. Empty input returns exactly `None`. Otherwise
return the sum of absolute values times the product of signs; any zero makes
the answer zero, and negative-count parity controls its sign. Exhaustive small
lists and random longer lists distinguish this from a sum or product of the
original values. Nonempty results must be exact integers.

### P135 — `can_arrange` (537 cases)

Input lists contain distinct finite real values; integers dominate the tests,
with fractional examples also included because the statement imposes no integer
restriction. Duplicate inputs are excluded. Return the greatest zero-based index
`i >= 1` with `arr[i] < arr[i-1]`; otherwise return `-1`, including empty and
singleton lists. It is not the first descent, the preceding index, or a test
against any earlier element. Cases include all permutations of small distinct
sets, increasing/decreasing sequences, several descents, negatives, and large
integers. Return an exact integer.

## Reference discrepancies and validation

The supplied references are useful examples, but two visibly violate their own
task statements. The grader intentionally rejects them:

- **P032:** on `[1, 2]` the reference returns `3`; the polynomial is `1 + 2*x`,
  whose root is `-0.5`. Its repeated squaring/popping does not find a root.
- **P124:** its month-length table gives April 29 days, so it rejects
  `"04-30-2020"`. The explicit rules give April 30 days.

The other eighteen supplied references pass. Independent correct implementations
pass all twenty tasks, including a bracketing/bisection root finder and a date
validator implementing the stated calendar rules. A different valid root for
the multi-root example and input-consuming root code both pass.

`test_verifier.py` is a standalone reproducible regression script. It exercises
94 verdicts, including 43 deliberately wrong task implementations, both boolean
filtering conventions, output noise, helper dataclasses, numeric return
normalization, input mutation, malformed API calls, missing functions, syntax
and runtime errors, premature exits, incorrect result shapes, cyclic/oversized
returns, actual import-time sleeping and function-time infinite loops, and
recovery after failures. Run `python3 test_verifier.py`.

Local validation used the available Linux Python **3.10.12** interpreter. Python
3.12 and NumPy were not installed locally, so those combinations could not be
executed here; the implementation uses APIs supported by Python 3.12 and does
not require NumPy. No package was installed to run validation.
