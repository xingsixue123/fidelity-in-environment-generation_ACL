# Grader decisions

The sole problem source is the supplied `spec_1/README.md` and its twenty task
files. No external task implementations, tests, or packages were obtained.
`verifier.py` is self-contained and exposes `verify(task_id, code)`, returning only
`"PASS"` or `"FAIL"`. `selftest.py` contains locally written validation programs.

## Execution and comparisons

- A submission is a complete Python module: it must supply its imports, helpers,
  and the required callable. The grader does not inject `List`, `poly`, or other
  names. Helpers, imports, classes, and top-level code are permitted. The module
  is loaded as `_candidate`, so a `__main__` guard behaves as it would on import.
- Every verification starts one fresh `sys.executable` subprocess, using `-I -B`,
  a temporary working directory next to the verifier, and a new process group.
  Submission source is compiled/executed only there. Tests call the function
  repeatedly in that process with freshly decoded arguments. Mutating arguments
  is permitted; function state must still yield correct results on later calls.
- All tasks have an **8-second wall limit for the entire subprocess**, including
  module loading and all calls. Linux resource limits are 6 CPU seconds soft / 7
  hard, 1.5 GiB address space, 4 MiB per ordinary output file, 64 file descriptors,
  and no core dumps. Numerical-library thread counts are set to one. Ordinary
  calls are much faster than these limits; the API is intended to finish within
  about ten seconds even on a hang. Cleanup kills the process group, including
  ordinary descendants, on successful completion as well as failure.
- stdout and stderr go to `/dev/null`. Printing, even printing `PASS`, cannot
  determine the verdict. Results travel through a separate bounded file and a
  tagged JSON protocol. The parent receives data only, never pickle or executable
  output, and checks every answer against its own expectations. Expected outputs
  and oracle code are not sent to the worker.
- Syntax errors, missing/noncallable functions, import or call exceptions,
  premature exits, timeouts, unsupported/cyclic/oversized outputs, malformed
  result messages, resource-limit failures, and grader-side errors return FAIL.
  Exceptions, including `SystemExit`, do not escape `verify`. Unknown task IDs,
  non-string arguments, empty source, and source exceeding 1,000,000 characters
  also return FAIL.
- Boolean answers must be booleans; `0` and `1` are not substitutes. Integer
  answers are compared exactly by numeric value: an exactly equal real-valued
  result such as `2.0` is accepted, but a boolean is not. Strings compare exactly.
  Specified list and tuple shapes are enforced, including ordering, length, and
  each element. List/tuple subclasses are normalized to those shapes. Standard
  real/integral numeric scalars, including numpy scalars, are normalized; numpy
  arrays and generators do not replace required Python lists/tuples. Complex
  numbers, strings standing for numbers, and NaN/infinite answers fail.
- Floating-point tolerances apply only to P002 and P032, as detailed below.
  Other integer-valued results use exact equality, including large integers.
- Cases combine examples, targeted boundaries, small exhaustive domains, and
  pseudorandom cases with a separate fixed seed per task. Several inputs repeat
  at the end to exercise state handling. No test depends on the candidate's
  previous results. There is no source-pattern matching or preferred algorithm.

This is a bounded functional grader, not a proof of correctness over infinite
domains. Resource isolation handles accidental hangs and excessive output; it
is not an OS security sandbox for deliberately hostile code. There is no seccomp,
filesystem/network namespace, or guarantee against descendants that deliberately
escape the process group. The surrounding evaluation environment must supply any
stronger security boundary. The verifier directory must be writable for temporary
working directories, which are removed after each call.

## Per-task decisions

### P000 — `has_close_elements`

Inputs are lists of finite real numbers and finite real thresholds. Empty and
singleton lists are allowed; zero and negative thresholds are allowed and yield
False. A pair means two distinct positions, so duplicate values qualify for a
positive threshold. The comparison is strictly `abs(a-b) < threshold`, with normal
Python floating-point arithmetic and no epsilon. Output is boolean. Cases include
unsorted inputs, duplicates, exact equality, just-above thresholds, negative
values, very small/large magnitudes, and exhaustive short lists.

### P002 — `truncate_number`

The input is a finite, strictly positive Python float, including positive integer
values represented as floats. Zero, negative values, NaN, and infinities are
outside the domain. Expected value is `number - floor(number)`, computed from the
actual binary float. A real numeric result must lie in `[0,1)` and satisfy
`math.isclose(result, expected, rel_tol=1e-12, abs_tol=1e-12)`. Cases include numbers
below one, exact integers, adjacent floats on either side of integers, binary
fractions, decimal-looking fractions, and large representable values.

### P006 — `parse_nested_parens`

Each nonempty group is a balanced word made only of `(` and `)`. Groups are
separated by ASCII spaces; multiple/leading/trailing spaces are allowed. The
empty or all-spaces string denotes no groups and returns `[]`. A group can contain
several adjacent balanced components (`()()` has depth one). Unbalanced inputs
and internal non-parenthesis characters are excluded. Output is a list of maximum
nesting depths in group order. Coverage includes all balanced words through five
pairs, mixed groups, repeated spaces, depth 120, and long shallow groups.

### P009 — `rolling_max`

Inputs are arbitrary integer lists, including empty lists, negative values,
duplicates, and large Python integers. Output is the list of inclusive prefix
maxima, with exactly the input length. Empty input returns `[]`. Tests distinguish
prefix maxima from sorting, a global maximum, adjacent-pair maxima, and a running
maximum incorrectly initialized to zero. No input-preservation requirement is
imposed.

### P022 — `filter_integers`

“Integer” follows Python's `isinstance(value, int)` convention. In particular,
`True` and `False` are retained because `bool` subclasses `int`; integral-valued
floats are excluded. This is an explicit resolution of a statement ambiguity.
Filtering preserves order, multiplicity, and retained boolean values, with no
coercion or recursive flattening. Empty input returns `[]`. Tests mix integers
with strings, floats (including NaN/infinity), booleans, None, lists, tuples,
dictionaries, sets, bytes, and complex values. Large positive/negative integers
are included. Numpy integer membership and arbitrary custom classes are not
exercised because the statement does not define a broader numeric type taxonomy.

### P023 — `strlen`

Any Python string is valid. Length is the number of Python Unicode code points,
not encoded bytes, display columns, or grapheme clusters. Empty strings,
whitespace, embedded NULs, combining marks, emoji sequences, non-ASCII characters,
and a lone surrogate are covered. The result must equal Python string length
exactly; trimming or normalization is not performed.

### P032 — `find_zero`

Inputs contain an even number of finite real coefficients, at least two, with
the last coefficient nonzero. Coefficients are in ascending power order, as the
provided `poly` implementation establishes; the duplicated `xs[1]` in its prose
is a typo. Thus the polynomial has odd degree and has a real zero. **Any real
root is accepted**, even when an example displays one particular root. The
provided `poly` helper is not itself graded.

Let `b[i] = xs[i] / max(abs(xs[j]))`. For a finite real answer `x`, Horner's rule
computes `p = sum(b[i]*x**i)` and `s = sum(abs(b[i])*abs(x)**i)`. Accept precisely
when both computed values are finite and `abs(p) <= 1e-7 + 1e-8*s`. Coefficient
normalization makes this residual tolerance invariant under rescaling the
polynomial; an unnormalized tiny polynomial cannot make any answer pass.
The relative term accommodates cancellation. Complex answers, even with zero
imaginary part, are excluded because a real solution is guaranteed.

Cases cover degrees 1, 3, 5, and 7, both leading-coefficient signs, zero internal
coefficients, irrational roots, several real roots, repeated roots, zero roots,
fractional coefficients, coefficient scaling, and roots outside small fixed
brackets (including ±1000). The residual is always computed from the original
parent-side coefficients, so candidate mutation cannot change the check.

### P039 — `prime_fib`

`n` is a positive integer and uses one-based indexing. Fibonacci values start
`0,1,1,2,3,...`; 0 and 1 are not prime. The oracle generates Fibonacci values and
tests primality by exact integer trial division. Tests exercise every index 1
through 11, including 233, 1597, 28657, 514229, 433494437, and 2971215073, plus
repeated calls out of order. Larger indices are not exercised because prime
Fibonacci values rapidly become expensive, and no performance specification is
given. Zero and negative indices are excluded. Output is exact numeric equality.

### P052 — `below_threshold`

Lists contain finite real numbers, and `t` is an integer. Every element must be
strictly less than `t`; equality fails. Empty input returns True by the usual
meaning of “all.” Negative numbers/thresholds, fractional elements, large
integers, and equality in every list position are covered. Output is boolean.

### P063 — `fibfib`

`n` is a nonnegative integer. The three stated base cases are exact; subsequent
terms are sums of the previous three, using arbitrary-precision integer
arithmetic. Tests cover 0 through 45, additional indices through 300, and
out-of-order repeats. The explicit request for efficiency is enforced through
these moderate indices and the common timeout; naive exponential recursion
cannot finish them, while iterative or memoized algorithms can. Negative
indices are excluded. Output is compared exactly, with no float tolerance.

### P076 — `is_simple_power`

The statement's untyped “numbers” and `n**int` are interpreted on the positive
integer domain shown in all its examples: `x >= 1`, `n >= 1`, with a nonnegative
integer exponent. This includes exponent zero, so `x=1` always succeeds, while
base one succeeds only for `x=1`. Zero/negative bases or targets, fractional
values, and negative exponents are not graded, since the statement does not
resolve those extensions. Output is boolean. Cases exhaust `x=1..100`,
`n=1..16`, then test large exact powers and their immediate neighbors, including
powers too large for floating-point logarithms to distinguish neighboring integers.

### P099 — `closest_integer`

Input is a finite decimal numeric string: signs, leading zeros, fractional
notation, trailing zeros, scientific notation, and surrounding ASCII whitespace
are accepted. Invalid strings, NaN, and infinity are excluded. The represented
decimal value is interpreted exactly, using `Decimal`; ties round away from zero
(`ROUND_HALF_UP`). This preserves the wording for decimal values that binary
floats cannot distinguish. Cases include negative and positive halves, equivalent
spellings of halves, just-below/above halves, values below one, integers,
high-precision decimal strings, and integers beyond `2**53`. Output compares
exactly to the rounded integer.

### P102 — `choose_num`

Inputs are finite, strictly positive real bounds, including integers and
fractional floats: the wording says “numbers,” rather than “integers.” The result
is the greatest even integer in the inclusive interval, or `-1` if none exists.
Reversed bounds are allowed and return `-1`, as the example requires. Compute
`u = floor(y)` and take the largest even integer at most `u`, then check it against
`x`. Tests include exhaustive small integer bounds, equal/reversed bounds,
fractional endpoints on either side of an even integer, narrow empty intervals,
and large exact integer endpoints. Output is exact numeric equality.

### P112 — `reverse_delete`

Both inputs are arbitrary strings. Delete every code point of `s` that occurs
anywhere in `c`, preserving the remaining order. This is membership deletion,
not substring replacement and not one deletion per occurrence in `c`. Compare
the remainder with its reversal, case-sensitively, without stripping punctuation
or whitespace. Empty and one-character strings are palindromes. The output must
be a tuple `(remaining_string, boolean)`. Cases include empty arguments, repeated
characters, Unicode, whitespace, NUL, and deletion to an empty string.

### P123 — `get_odd_collatz`

`n` is a positive integer. Follow the stated recurrence using integer division,
include the starting value if odd, and stop upon the first 1, which is included.
Return the odd terms in increasing numeric order as a list. No hypothetical
nonterminating trajectory is used: every chosen input reaches 1. Coverage
includes 1 through 200, long familiar trajectories, deterministic generated
starts up to one million, powers of two, and starts above `2**53` that detect
lossy floating-point halving. Zero and negatives are excluded.

### P124 — `valid_date`

Every input is a string, and malformed strings must return False rather than
raise. The required format is interpreted literally as **exactly two ASCII
month digits, a hyphen, two ASCII day digits, a hyphen, four ASCII year digits**.
No trimming, extra components, Unicode digits, signs, or alternate widths are
accepted. This resolves the otherwise unspecified padding/year-validation issue.

Only the listed month/day limits apply: February has 29 days **in every year**.
Gregorian leap-year rules are intentionally not added. Years `0000` through
`9999` satisfy the specified format; the statement sets no other year limit.
All months are tested at their day boundaries, across several years, together
with empty strings, invalid months, malformed separators, widths, and text.
Output is boolean.

### P126 — `is_sorted`

Input is a list of nonnegative integers. “More than 1 duplicate” means at most
two occurrences of any value, as the examples clarify. Values must be in
nondecreasing order. Empty/singleton lists are valid and return True; two equal
values are allowed, three are not. Tests exhaust lists through length five over
`0..3`, and include longer ordered/unordered lists, repeated values, zero, and
large integers. Output is boolean.

### P127 — `intersection`

Each interval is an ordered integer pair `(start,end)` with `start <= end`;
negative and equal endpoints are valid. Intersection length is the geometric
length `min(ends)-max(starts)`, **not** the number of integer points. This follows
the explicit `(2,3)` length-one example. Disjoint, point, and length-one
intersections return `"NO"`; lengths that are primes at least two return `"YES"`.
Output must be exactly that uppercase string. Cases cover exhaustive small
interval pairs, containment, symmetry, touching/disjoint intervals, prime and
composite lengths (including perfect squares), and large translated endpoints.

### P128 — `prod_signs`

Input is an integer list, with empty input returning exactly None. Otherwise,
multiply the sum of absolute values by the product of individual signs. Any
zero makes the answer zero; the parity of the count of negatives determines the
remaining sign. Tests exhaust lists through length five over `-2..2`, plus mixed
longer arrays and large integers. Products of magnitudes, signed sums, and using
the sign of the sum are incorrect. Numeric results compare exactly.

### P135 — `can_arrange`

Input is an integer list with distinct values; negative integers are allowed.
Indices are zero-based, as the example demonstrates. Return the greatest index
`i >= 1` for which `arr[i] < arr[i-1]`, or `-1` if there is no such index. Empty
and singleton lists have no predecessor comparison and return `-1`. No
wraparound comparison with the last element is made. Tests exhaust permutations
of all subsets of five values, with additional increasing/decreasing arrays,
large/negative values, and generated distinct arrays. Output compares exactly.

## Validation

Run `python3 -B selftest.py`. The self-test uses a separately written correct
program for every task and at least two deliberately wrong programs per task.
It also checks syntax/import/call errors, missing functions, invalid API inputs,
early process exit, strict booleans, nonfinite and cyclic outputs, noisy correct
submissions, input mutation, alternate polynomial roots, both top-level and
function-level infinite loops, and a sleeping submission that exercises the
wall-clock limit independently of the CPU limit. These 86 checks passed locally
(the wall-clock check was also run separately). No downloads or packages are
needed. The available development interpreter is Python 3.10.12; the code uses
standard-library APIs and syntax available in the target Python 3.12. Python
3.12 and numpy are not installed locally, so runtime validation of that interpreter
and numpy scalar interoperability was unavailable.
