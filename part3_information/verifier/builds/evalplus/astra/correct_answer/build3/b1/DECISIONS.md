# Grader decisions

`verifier.py` exports `verify(task_id, code) -> "PASS" | "FAIL"` for all 20
requested task IDs. It is self-contained and does not read the task statements
or supplied references at grading time. `test_verifier.py` contains reproducible
local regression checks.

## Authority and ambiguities

The supplied task statements define the required behavior. The supplied reference
programs were inspected and tested as examples, not used to produce expected
outputs. Two references contradict explicit requirements:

* **P032:** the supplied `find_zero([1, 2])` returns `3`, whereas the polynomial's
  root is `-0.5`. That reference is rejected. Any real root is acceptable; the
  cubic example's displayed root `1.0` does not require selecting the smallest
  root.
* **P124:** the supplied reference's April entry is 29 days, so it rejects
  `04-30-2023`. The statement explicitly permits 30 days in April. That reference
  is rejected.

For underspecified numeric domains, the grader uses ordinary finite values and
the conventions below. In particular, P076 uses positive integer bases and
arguments and nonnegative integer exponents; P102 uses positive integer bounds.
These choices agree with the examples and supplied implementations. No behavior
is required for invalid argument types or inputs outside the documented domains.
Malformed date **strings** are valid inputs to P124 and must return `False`.

## Execution and comparison

Every task uses the same resource policy: **12 seconds wall time**, **8 seconds
CPU time** (9-second hard CPU limit), **1 GiB virtual address space**, 16 MiB
maximum output file, and 64 open file descriptors. These budgets cover loading
the submission and all test cases together. Source is limited to 1,048,576 Python
characters. Ordinary passing programs finish in substantially less than a
second locally; the limits are intended to allow standard-library and NumPy
implementations without requiring a particular algorithm, except that P063
explicitly asks for efficient computation.

* A fresh `sys.executable -I -B` subprocess runs each submission in a temporary
  directory. The source executes as a module named `__submission__`, with its
  own globals and module registration, so imports, helpers, decorators, and
  annotations work. No implicit task imports or helper definitions are injected.
  `if __name__ == '__main__'` demonstrations are not executed.
* The parent constructs all inputs and expected answers independently. The
  child receives inputs and the function name, but no expected answers. Each
  call receives freshly decoded arguments; mutating an argument is permitted.
  Returned objects are serialized immediately, so later mutations do not alter
  earlier results. The same function instance is called repeatedly in that
  subprocess, including some repeated inputs.
* Standard output and standard error go to `/dev/null`; printing cannot spoof
  a verdict or fill a captured-output buffer. Results use a bounded JSON file
  and a type-preserving protocol, with no pickle or evaluation in the parent.
  Result collection rejects nonregular files and symlinks without blocking.
* Syntax errors, missing/noncallable functions, exceptions, abnormal exits,
  timeouts, malformed/incomplete results, unsupported result types, and
  resource-limit failures return `FAIL`. An early successful process exit does
  not pass without all results. The process group is killed after completion or
  timeout to clean up ordinary descendants. The public API catches errors and
  returns `FAIL`, including for unknown IDs and invalid API argument types.
* Boolean outputs must be booleans, integer outputs must be integral values
  excluding booleans, and list/tuple distinctions are enforced where specified.
  NumPy scalar booleans and integers are normalized to their Python equivalents.
  Numeric scalar outputs for P002 and P032 may be real numbers (including Decimal
  and real NumPy scalars); nonfinite results and complex numbers fail. Lists of
  integers require integer elements, preserving order and multiplicity. Strings
  and `None` are exact. Iterators and NumPy arrays do not replace requested lists.
* P002 uses `isclose` with relative tolerance `1e-10`, absolute tolerance `1e-12`,
  and separately requires `0 <= result < 1`. P032 uses the property check below.
  All other comparisons are exact, without accepting truthy substitutes.

The subprocess and resource limits contain routine broken or slow submissions;
they are **not an operating-system security sandbox** against deliberately
hostile code with filesystem access. No third-party packages are required by the
grader. NumPy imports are allowed when available. Numerical-library thread counts
are limited to one to avoid unnecessary resource use.

## Per-task contracts and tests

All random cases use a local `random.Random` with a fixed seed derived from the
task ID; calls do not change the caller's random state. Exhaustive cases cover
small domains, and targeted and random cases broaden the coverage. Counts below
include deliberate repetitions. Listed sizes describe test coverage, not a proof
that untested inputs are correct.

| Task / function | Input and semantic decision | Comparison and coverage |
| --- | --- | --- |
| **P000** `has_close_elements` | Finite real numbers and finite real thresholds, including zero and negative thresholds. Two distinct list positions are required; equal values at different positions may qualify. Distance is strictly less than the threshold. Empty and singleton lists return `False`. | Exact boolean. **907 cases:** exhaustive lists of length 0–4 over three signed values, six thresholds, unsorted lists, duplicates, negatives, and adjacent representable thresholds just below/at/above actual distances. |
| **P002** `truncate_number` | Positive finite Python floats. Return `number - floor(number)`, including zero for integral inputs. Negative inputs, NaN, and infinities are excluded. | Numeric tolerance specified above. **243 cases:** fractions below one, integral inputs, floats immediately around integer boundaries, tiny positive values, large integral floats, and randomized fractional parts. |
| **P006** `parse_nested_parens` | Each nonempty space-delimited token is a balanced parenthesis string. A token may concatenate balanced components, such as `()(())`; its answer is the maximum simultaneous nesting depth. Literal spaces may repeat or surround groups. Empty/all-space input returns `[]`. Malformed parentheses and other whitespace conventions are excluded. | Exact list of integers. **346 cases:** all balanced strings with 1–6 pairs, varied group separators, mixed nesting, depth 80, and 300 sequential pairs to distinguish depth from total opens. |
| **P009** `rolling_max` | Lists of arbitrary signed integers, including empty lists, repeated values, and large Python integers. Each output element is the maximum of the prefix ending at that position. | Exact list of integers. **300 cases:** exhaustive short lists, all-negative/decreasing/constant inputs, repeated maxima, large integers, and random lists. |
| **P022** `filter_integers` | Heterogeneous lists of ordinary built-in Python values. Retain built-in `int` values in original order, with duplicates. **Exclude booleans**, integer-valued floats, complex values, numeric strings, and nested integers; this resolves the wording using the supplied reference's `type(value) == int`. Custom integer subclasses are not tested. | Exact list of integers. **209 cases:** isolated types, mixtures, booleans beside 0/1, negative and large integers, bytes, containers, complex numbers, nonfinite floats, and random mixtures. |
| **P023** `strlen` | Arbitrary Python strings. Length means Python Unicode code points, not encoded bytes or displayed grapheme clusters. | Exact integer. **174 cases:** empty strings, whitespace, NUL, newlines, combining marks, emoji/ZWJ sequences, CJK, lone surrogates, random strings, and length 20,000. |
| **P032** `find_zero` | Coefficients are in ascending degree order. An even number of finite real coefficients, at least two, with a nonzero final coefficient describes an odd-degree polynomial. Any finite real root is accepted, including zero and any of several roots. The repeated `xs[1]` in the helper's prose is a typo; the helper code and examples determine coefficient order. | **137 cases**, degrees 1, 3, 5, 7: linear roots, roots beyond a small search interval, positive/negative leading coefficients, zero coefficients, multiple/repeated roots, random coefficients, and products with known roots and positive quadratic factors. Evaluate `p(x)` with 80-digit Decimal Horner arithmetic. Require `abs(p(x)) <= 1e-7 * sum(abs(a_i)*abs(x)**i) + 1e-9 * max(abs(a_i))`, and enforce the Cauchy root bound with a small rounding allowance. This tolerates numerical error without requiring a particular solver or root selection. |
| **P039** `prime_fib` | Positive integer `n`, counting distinct prime Fibonacci values starting with 2, 3, 5, 13, 89. The repeated Fibonacci value 1 is not prime. Zero/negative indices are excluded. | Exact integer. **15 calls**, covering every index 1–11 and repeated/reordered queries. Expected values come from Fibonacci generation and exact trial-division primality testing. Higher indices are not tested because unrestricted prime discovery would unfairly exhaust the shared time budget. |
| **P052** `below_threshold` | Lists of finite real numbers and integer thresholds. Every element must be strictly less than the threshold. Empty lists return `True` by universal quantification. | Exact boolean. **592 cases:** exhaustive small signed lists and thresholds, equality, nonintegral values, negative thresholds, large integers, and random lists. |
| **P063** `fibfib` | Nonnegative integer `n`. Bases are exactly 0, 0, 1 and subsequent terms sum the preceding three. Negative indices are excluded. | Exact arbitrary-precision integer. **57 calls**, including every index 0–44 and larger indices through 300. Checks indexing, base cases, overflow/float approximations, and the explicit efficiency requirement. Memoized recursion and iterative implementations both pass. |
| **P076** `is_simple_power` | Positive integers `x` and `n`; the exponent is a nonnegative integer. Thus every positive base has power 1 at exponent zero, and base 1 has no other power. Zero/negative/fractional bases and negative exponents are outside this chosen domain. | Exact boolean. **1,007 cases:** all `x=1..79` against bases 1–11, composite bases, large exact powers and immediate neighbors through `100**20`, exponent-zero cases, and base 1 with a large argument. |
| **P099** `closest_integer` | Strings encoding finite decimal numbers, including signs, leading/trailing spaces, decimal points, trailing zeros, and exponent notation. Nearest integer, with exact halfway cases rounded away from zero. No NaN, infinity, or malformed strings. Test strings have sufficient precision that binary-float and exact-decimal interpretations agree on the required result; precision beyond binary-float resolution is deliberately not adjudicated. | Exact integer, using Decimal `ROUND_HALF_UP` as an independent oracle. **790 cases:** positive/negative integers, both signs around half boundaries, `.5`/`-.5`, trailing-zero ties, scientific notation, randomized decimals, and magnitudes near one billion. |
| **P102** `choose_num` | Positive integer bounds; the interval is inclusive, and `x > y` returns `-1`. Return the greatest even integer in the interval, or `-1` if none exists. Nonintegral bounds are excluded. | Exact integer. **1,065 cases:** all bound pairs 1–31, singleton parity, reversed bounds, random short intervals, and short intervals near `10**20`. Widths are modest so enumeration as in the supplied reference remains acceptable. |
| **P112** `reverse_delete` | Arbitrary strings. Delete every occurrence of every character appearing anywhere in `c`. Character matching is literal and case-sensitive. Then test the remaining string for a palindrome; empty and singleton strings are palindromes. | Exact **tuple** `(str, bool)`. **367 cases:** exhaustive short binary strings/deletion sets, duplicate deletion characters, empty strings, Unicode, punctuation that resembles regex syntax, NUL, random text, and constructed palindromes. |
| **P123** `get_odd_collatz` | Positive integer starts. Include the start when odd and include terminal 1; stop at the first 1. Return odd terms in increasing numeric order. All tested trajectories terminate; no general proof of the Collatz conjecture is assumed. | Exact list of integers. **412 cases:** starts 1–300, longer known trajectories such as 837799, random starts through 200,000, and powers of two or 3/5 times powers of two through exponent 100. Integer arithmetic avoids large-value float corruption. |
| **P124** `valid_date` | Strings in exact ASCII `mm-dd-yyyy` format: two digit month/day fields, four digit year, hyphens at the required positions, and no surrounding whitespace. Year `0000` is allowed because the rules give no year bounds. February permits 29 days in **every** year; Gregorian leap-year logic would add an unstated rule. April, June, September, November have 30 days. Non-ASCII digit-format conventions are not tested. | Exact boolean. **632 cases:** all month values 00–13 and days 00–32, multiple years including 0000/1900/2000, February and April boundaries, malformed widths/separators/year fields, missing fields, extra text, whitespace, and mutated formats. |
| **P126** `is_sorted` | Lists of nonnegative integers. Ascending means nondecreasing. “More than 1 duplicate” means more than two occurrences of the same value, as demonstrated by the examples. Empty/singleton lists return `True`. | Exact boolean. **1,247 cases:** all lists of length 0–6 over three values, unordered lists with low counts, sorted lists with excessive duplicates, arbitrary-precision integers, and longer sorted lists with one or two copies of each value. |
| **P127** `intersection` | Two pairs of integers with ordered endpoints; signed endpoints and zero-width intervals are valid. Length is `min(end1,end2) - max(start1,start2)`, **not** the number of included integer points. Lengths below 2 are not prime, including disjoint/touching intervals. | Exact uppercase `"YES"`/`"NO"`. **998 cases:** all pairs of small closed intervals, symmetry/containment/disjointness, prime and composite lengths, perfect squares, negative endpoints, and huge translations that preserve length. |
| **P128** `prod_signs` | Lists of signed integers, including zero. Empty returns `None`. Otherwise multiply the sum of absolute values by the product of signs; any zero makes the result zero and negative parity determines the sign. | Exact integer or `None`. **955 cases:** exhaustive lists of length 0–4 over five values, mixed signs, odd/even negative counts, zero positions, arbitrary-precision integers, and random lists. |
| **P135** `can_arrange` | Lists of distinct finite real numeric values. Return the **largest zero-based index** `i >= 1` with `arr[i] < arr[i-1]`; the predecessor is adjacent, not any earlier value. Empty/singleton/ascending lists return `-1`. Duplicate-valued inputs are excluded. | Exact integer. **1,041 cases:** every permutation of lengths 0–6, multiple descents, descents at either end, signed/fractional/large values, random distinct arrays, and increasing arrays. |

## Validation

`python3 test_verifier.py` checks one independently written correct program for
each task, 58 deliberate wrong implementations across all tasks, and runtime/
protocol failures. The correct root finder uses bisection, including returning
a different valid root from the cubic example. Additional checks cover in-place
input mutation, printing to both output streams, decorators, Decimal output,
ordinary child-process cleanup, cyclic return objects, excessive allocation,
FIFO/symlink result files, syntax errors, missing functions, exceptions, early
exit, boolean/integer confusion, infinite loops, and sleeping at module load.

All available local regression checks pass (11,494 individual task cases across
the 20 suites). Validation ran on the available Python 3.10.12 interpreter; the
grader uses standard APIs supported by the target Python 3.12, but that runtime
was not available for a local run. The optional NumPy checks are skipped locally
because NumPy is not installed; nothing was downloaded or installed. The
supplied references were also checked: 18 pass, and P032/P124 fail for the
explicit statement conflicts described above.

As with any finite hidden test suite, `PASS` means the submitted implementation
satisfied all selected tests; it does not establish correctness for every
possible input or rule out a submission tailored to these tests.
