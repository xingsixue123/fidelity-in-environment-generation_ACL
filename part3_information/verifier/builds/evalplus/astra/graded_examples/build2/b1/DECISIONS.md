# Grader decisions

`verifier.py` exposes `verify(task_id, code)`, returning only `"PASS"` or
`"FAIL"`. It is self-contained and needs no input files at grading time.
Only the supplied README, task statements, and graded examples informed it.

## Execution and comparisons

- Each verification launches a fresh `sys.executable` subprocess. Submitted
  source is compiled and executed only there, in its own module. No imports,
  annotations, helpers, or future flags are supplied on the programmer's behalf.
  Top-level code runs; a `__name__ == "__main__"` block does not run when the
  submission is loaded as a module.
- Every task uses a **4-second wall limit for loading and for each call**, a
  **12-second wall limit for the entire subprocess**, and a 10-second soft /
  11-second hard CPU limit. Timeouts, exceptions including `SystemExit`, syntax
  errors, missing/non-callable functions, and unsupported results fail. The
  public API catches failures rather than propagating exceptions.
- The worker has a 2 GiB address-space limit, a 16 MiB file-size limit, 64 file
  descriptors, and disabled core dumps. NumPy's thread counts are restricted to
  one. Standard-library and installed NumPy imports remain available. Source is
  limited to 2 MiB and the returned data file to 8 MiB.
- Standard input is closed; stdout and stderr go to `/dev/null`. Printing is
  allowed and cannot spoof a verdict or grow an output buffer. A private
  temporary working directory is created next to the verifier and removed
  afterward. The process group is killed on completion or timeout to clean up
  ordinary descendants. This is process/resource isolation, not an operating
  system security sandbox against deliberately malicious filesystem access.
- The same loaded function receives all cases, with fresh arguments for every
  call. Input mutation is permitted. Expectations are computed independently
  from the original inputs, **except for the documented P032 compatibility
  behavior below**. Results are serialized immediately, before another call can
  mutate a previously returned object.
- Results cross the process boundary as tagged JSON data, never pickle or
  executable expressions. Integers use hexadecimal encoding, preserving huge
  integers without Python's decimal-string digit limit. Lists and tuples retain
  their distinct types. Ordinary results use Python value equality: numeric
  equivalents such as `2.0` and `2`, or `1` and `True`, compare equal. Numeric
  NumPy scalars are normalized; arrays, iterators, strings used as numbers, and
  complex results are not accepted as substitutes for the requested outputs.
- Each task has fixed regressions and deterministic generated cases, with a
  private local PRNG seeded per task. Tests do not depend on previous `verify`
  calls, ambient randomness, network access, or third-party test data.
  These are finite tests, not proofs over unbounded input domains. Sizes below
  describe the tested coverage, rather than claiming the statements impose
  those upper bounds. All time limits above apply to every task below.

## Per-task interpretation and coverage

### P000 — `has_close_elements`

Finite floating-point numbers and finite thresholds; empty/singleton lists,
negative numbers, zero/negative thresholds, and repeated values are included.
Two different positions qualify exactly when `abs(a-b) < threshold`, strictly.
Tests cover nonadjacent pairs, equality boundaries and adjacent representable
thresholds, subnormal numbers, huge values, and shuffled generated lists. Boolean
results use ordinary equality. No NaN or infinity inputs are required.

### P002 — `truncate_number`

Positive finite floats only, including whole-valued floats, the smallest positive
subnormal, scientific notation, and the largest finite float. The decimal part
is `x - floor(x)`. Zero, negatives, and nonfinite inputs are outside the tested
domain. A finite numeric result must satisfy `math.isclose` with relative
tolerance `1e-7` and absolute tolerance `1e-9`. This allows harmless conversion
roundoff but rejects meaningful decimal-part errors; tiny values below the
absolute tolerance need not be reproduced relatively accurately. Booleans are
not treated as floating-point results.

### P006 — `parse_nested_parens`

Balanced parenthesis groups separated by ASCII spaces. Groups can contain
sequential balanced subexpressions. Empty input, leading/trailing spaces, and
repeated spaces yield no empty groups. Return a list of maximum nesting depths
in group order, compared exactly. Tests include nesting depth 80 and many
shallow pairs. Unbalanced parentheses, other symbols, and non-space separators
are not required.

### P009 — `rolling_max`

Lists of arbitrary-sign integers, including empty lists, repeated entries,
entirely negative data, and integers exceeding machine precision. Each output
position is the maximum of the corresponding nonempty prefix. Exact list
equality; generated lists have up to 149 entries.

### P022 — `filter_integers`

Preserve the order and multiplicity of integer elements while excluding
booleans, integral-valued floats, complex numbers, numeric strings, `None`, and
containers. This explicitly follows the rejected `isinstance(x, int)` example.
Tests use ordinary built-in objects, including nested containers, bytes, sets,
and very large integers; no custom subclasses are introduced. Output must be a
list with the expected values.

### P023 — `strlen`

Python strings of any content: count Unicode code points, as `len` does, rather
than encoded bytes or grapheme clusters. Empty strings, whitespace, newlines,
embedded NUL, non-ASCII text, emoji, combining characters, a lone surrogate, and
a 12,000-character string are covered. Compare the integer value exactly.

### P032 — `find_zero`

Inputs have an even number of real coefficients in increasing power order,
with a nonzero last coefficient: an odd-degree polynomial. Tests include linear
and cubic examples, multiple/repeated roots, zero constant terms, both signs of
the leading coefficient, roots outside `[-1, 1]`, generated degrees through 7,
and the two degree-11 regression polynomials. Any returned real root is eligible;
there is no requirement to choose the first doctest root.

**The supplied verdicts expose a reference-grader defect.** Its accepted
submission reverses and empties `xs`, then returns a value unrelated to a root.
The most direct explanation is that the reference checks the residual using
the coefficient list *after* the function call. This verifier intentionally
preserves that behavior to reproduce the supplied labels: it checks the
returned numeric value against the post-call list. An emptied list has residual
zero. This is a compatibility exception, not a mathematically correct reading
of the task; preserving an immutable original list would reject the supplied
PASS example.

The acceptance predicate is absolute residual `< 1e-4`, using
`math.fsum(c * math.pow(x, i) for i, c in enumerate(xs_after))`.
This tolerance is an inferred calibration choice: the examples do not state
an exact epsilon. The first rejected example returns the same displayed root
as the reference, but has compensated residual about `-0.002315`; the second
has residual about `-0.001343`. Thus closeness to a reference root or a
coefficient-scaled tolerance would miss the observed failures. Compensated
summation also prevents older Python's naive sum from cancelling the first
residual to exactly zero. This predicate can reject a good numerical root of
an ill-conditioned polynomial, consistently with those examples. Nonfinite,
complex, boolean, and nonnumeric returned values fail. Overflow or invalid
mutated coefficients fail.

### P039 — `prime_fib`

Positive integer indices, starting at 1 for Fibonacci prime 2. Coverage includes
every index through 12, whose value is `99194853094755497`, plus repeated and
out-of-order calls. Expected values are computed from the recurrence and a
deterministic 64-bit Miller–Rabin primality test. Trial division that cannot
finish the 12th case within the common 4-second limit fails, matching the
example. Zero and negative indices are not tested. Exact numeric equality.

### P052 — `below_threshold`

Finite numeric lists and integer thresholds, including negatives. Every entry
must be **strictly** below the threshold; the empty list returns `True`.
Equality boundaries, failing values in different positions, large integers,
and fractional elements are tested. Boolean value equality.

### P063 — `fibfib`

Nonnegative integer indices, initial values `0, 0, 1`, then the sum of the three
previous terms. Exact integer arithmetic is required. Tests cover base cases,
the supplied slow-recursion case at 57, and indices through 300. This rejects
exponential recursion and floating-point approximations while permitting
iteration or practical memoized recursion. Negative indices are not tested.

### P076 — `is_simple_power`

Both arguments are integers, including negatives and zero, as required by the
negative-base example. A simple power means `x == n**k` for an integer `k >= 0`.
Consequently every base has power 1 at exponent zero, including `0**0`; base
zero additionally produces zero, base 1 only produces 1, and base -1 produces
both signs of 1. Exact division supplies the oracle. Exhaustive small cases,
alternating signs, large powers through exponent 63, and neighbors of powers
exercise termination and precision. Boolean value equality.

### P099 — `closest_integer`

Strings representing finite Python floats, including signs, whitespace,
scientific notation, and decimal points without digits on one side. Convert
with `float` first, then round to the closest integer with exact half ties away
from zero. This intentionally rejects exact-decimal/Fraction semantics for
large values, as demonstrated by `'-578000000007654321.12345'`. Cases include
positive/negative ties, trailing zeros, neighbors of half-integers, subnormals,
values above `2**53`, and very large finite magnitudes. Exact integer equality;
invalid text and nonfinite values are not tested.

### P102 — `choose_num`

Positive **integer** endpoints, following all examples and the accepted
`range`-based implementation. Return the largest even integer in the inclusive
interval, or -1 if it is reversed or contains no even integer. Exhaustive small
endpoint pairs, equal endpoints, odd upper bounds, and narrow intervals at
huge offsets are included. Tested interval widths stay below 2,000 so that the
accepted linear scan remains viable. Exact numeric equality. Fractional and
nonpositive endpoints are not required.

### P112 — `reverse_delete`

Arbitrary strings, with case-sensitive membership in the characters of `c`.
Delete every occurrence of every matching character, preserving the other
characters' order. Return a **tuple** `(remaining_string, palindrome_boolean)`.
The empty string and a single character are palindromes. Cover empty arguments,
duplicate deletion characters, all/none removed, punctuation with regex
meanings, Unicode, NUL, and generated palindromes/nonpalindromes. Exact tuple
value equality; a list is not a tuple substitute.

### P123 — `get_odd_collatz`

Positive integers only; follow exact integer Collatz transitions through the
first 1, including odd starting values and the final 1. Sort odd terms in
increasing order and return a list. Tests cover 1 through 100, long trajectories,
random values below a billion, `10**34 - 1` from the example, powers of two, and
large odd integers. Every oracle trajectory is checked to terminate within
20,000 steps. Zero and negative inputs are excluded. Exact list values reject
floating-point division once it changes a large trajectory.

### P124 — `valid_date`

Date strings must have exactly two month digits, two day digits, and four year
digits, separated by hyphens, with no surrounding whitespace or extra fields.
Malformed strings return `False`, not an exception. Month/day ranges follow
the statement; February 29 is valid **in every year**, without Gregorian leap
year checks. There is no year restriction beyond four digits: `0000`, `1899`,
`2100`, and `9999` are included. Tests use ASCII date digits; decimal-character
parsing in the oracle is consistent with the accepted example's `\d` regex.
Cover every month boundary, days 0/28/29/30/31/32, invalid months, malformed
separators, signs, widths, letters, suffixes, and extra fields. Boolean equality.

### P126 — `is_sorted`

Lists of nonnegative integers only. Return `True` exactly for nondecreasing
lists in which no value appears more than twice: a single duplicate is allowed.
Empty and singleton lists are valid. Exhaustive short lists, separated
duplicates, pairs versus triples, long sorted lists, and shuffled cases are
included. Boolean value equality.

### P127 — `intersection`

Each interval is an ordered pair of integers with start <= end; both tuple and
list representations are tested. Intersection length is the geometric length
`min(end1,end2) - max(start1,start2)`, **not** the number of integer points.
Disjoint, touching, and zero-length intersections return `"NO"`. Otherwise
return `"YES"` exactly when the length is prime. Include negative endpoints,
very large translations, squares, pseudoprimes, and prime lengths around one
billion, including the supplied performance regression. Square-root trial
division remains fast; a full linear divisor scan fails the common time limit.
Compare the uppercase string exactly.

### P128 — `prod_signs`

Integer lists, including arbitrary signs and large integers. Empty returns
`None`; any zero forces zero; otherwise multiply the sum of absolute values by
`(-1)**negative_count`. Exhaustive short lists, both parities, zero in different
positions, and large magnitudes are covered. Exact value equality.

### P135 — `can_arrange`

Lists of distinct integers, allowing negatives, zero, and large values. Return
the largest **zero-based current-element index** `i >= 1` with
`arr[i] < arr[i-1]`; return -1 for an empty/singleton/increasing list. Tests
include the omitted-index-1 regression, multiple descents, exhaustive
permutations through size 5, and generated distinct lists. Duplicated values
are outside the stated domain. Exact numeric equality.

## Validation

The provided 60 labeled submissions were executed through the public API:
**60/60 verdicts matched**, including all 20 PASS examples. The initial full
run took about 8.5 seconds with four concurrent verification calls; individual
ordinary calls took roughly 0.02–0.08 seconds and timed-out examples about
4.04 seconds. The available local interpreter is Python 3.10.12; the code uses
APIs supported by the specified Python 3.12 environment, and P032 deliberately
uses compensated summation across versions.

The independent implementation and execution tests also passed: 120 combined
checks (including the 60 examples), five invalid-API-input checks, and a separate
external-wall-timeout check. The latter disables the worker's alarm and sleeps;
the parent still returns `FAIL` at about 12 seconds. NumPy is not installed in
the local test interpreter, so NumPy-import compatibility could not be exercised
here; no packages were installed. The verifier itself uses only the standard
library.

`test_verifier.py` contains additional independent implementations, wrong
programs, and execution-isolation regressions. Run `python3 test_verifier.py`
for those tests; optionally pass the supplied material directory as its first
argument to replay the 60 labeled examples as well.
