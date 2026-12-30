# Grading decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. It is
self-contained and uses only the standard library. `test_verifier.py` contains
repeatable offline regression tests, not additional runtime dependencies.

## Common rules

- The task statements determine correctness. The supplied reference programs
  were also inspected and tested; discrepancies are recorded below.
- Each call starts one fresh subprocess using `sys.executable -I`. Only that
  child compiles and executes the complete submitted program. Helpers, imports,
  extra definitions, and ordinary top-level code are allowed. The requested name
  must be callable. The submission runs as `__main__`, with its own module.
- Cases within a call use the same function instance. Every invocation receives
  freshly reconstructed arguments. Mutating inputs is allowed; no purity or
  implementation-style requirement is imposed. Answers remain in the parent.
- Each task has deterministic examples, boundary cases, and either exhaustive
  small inputs or seeded random inputs, often both. Seeds are fixed per task.
  Test sizes are bounded to allow straightforward correct algorithms. Finite
  testing cannot establish correctness on every possible input.
- Booleans must be boolean values, not truthy strings or integers. NumPy boolean
  scalars are recognized. Integer results are compared by exact numeric equality;
  an exactly equivalent real scalar is accepted, but booleans are excluded.
  Arbitrarily large Python integers retain their precision. Strings and `None`
  must match exactly. Lists must be lists, and the explicitly requested tuple
  in P112 must be a tuple; contents and order are checked recursively. NumPy
  integral/real scalars are supported through Python's numeric abstractions;
  arrays are not substituted for lists. NaN, infinity, complex results, generators,
  and unsupported result types fail. P002 and P032 use the tolerances below.
- Unless explicitly listed otherwise, inputs satisfy the stated types and
  preconditions. No contract is imposed on invalid numeric inputs, unbalanced
  parentheses, reversed interval endpoints, or other excluded inputs. For the
  date validator, malformed strings are valid *test inputs* and must return False.
- All tasks share a 10-second wall timeout for import plus all calls, an 8-second
  soft / 9-second hard CPU limit, a 1.5-GiB address-space limit, a 64-descriptor
  limit, and disabled core dumps. BLAS thread counts are set to one. Submitted
  source is limited to 1 MiB; result transport and individual file sizes to
  8 MiB. These limits are far above the supplied cases' ordinary needs.
- Stdout and stderr are redirected to the null device at the descriptor level;
  printing does not count as an answer or accumulate in the parent. Results use
  a separate descriptor and a typed JSON protocol, never pickle. Oversized or
  malformed results fail. Missing functions, syntax errors, exceptions (including
  `SystemExit`), premature exits, and resource/time-limit violations fail.
- The process group is killed and the child reaped on both success and failure.
  Temporary work directories are created beside `verifier.py` and removed after
  use, so that directory must be writable. Ordinary calls took under 0.1 second
  locally; timeout calls took approximately 8–10 seconds. Unexpected grader
  errors are caught and produce `FAIL`, rather than escaping to the caller.
- This is subprocess and resource isolation for unreliable submitted programs,
  not an operating-system security sandbox against intentionally hostile code.
  Network isolation is supplied by the specified grading environment.

## Per-task interpretation and coverage

| Task / function | Valid inputs and expected behavior | Coverage and comparison |
| --- | --- | --- |
| P000 `has_close_elements` | Lists of finite real numbers and a finite real threshold. Distinct **positions** must have absolute difference strictly less than the threshold. Empty/singleton lists return False. Zero and negative thresholds return False, including for duplicate values. | 679 cases: exhaustive short lists, unordered/nonadjacent pairs, duplicates, negatives, exact threshold equality, neighboring floats, and very small/large magnitudes. Exact boolean. |
| P002 `truncate_number` | Finite, strictly positive floating-point numbers. The fractional part is `number - floor(number)`. Positive integral floats return zero. Zero, negatives, NaN, and infinity are excluded. | 326 cases, including either side of integer boundaries, tiny positives, large integral floats, and nonterminating binary fractions. Result must be in `[0, 1)` and satisfy `isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12)`. |
| P006 `parse_nested_parens` | Zero or more balanced groups of `(` and `)`, separated by literal spaces. Leading, trailing, and repeated spaces are allowed; no groups gives `[]`. A group can contain adjacent balanced components, as in `()()`. Return each group's maximum simultaneous open-parenthesis count. | 222 cases: every balanced word up to five pairs, randomly combined groups, varying spaces, and nesting depth 250. Exact ordered list. Other whitespace and unbalanced groups are not tested. |
| P009 `rolling_max` | Lists of integers, including negatives, duplicates, arbitrarily large integers, and the empty list. Element `i` of the result is the maximum of the input prefix ending at `i`. | 489 cases: exhaustive short lists, all-negative inputs, descending inputs, repeated maxima, and random sequences. Exact ordered list. |
| P022 `filter_integers` | Lists of heterogeneous Python values. Keep exact built-in integers in original order, including repeats, zero, negatives, and large integers. Exclude booleans, even though Python makes `bool` an `int` subclass. Integer-valued floats are excluded. This resolves "integers" consistently with the supplied reference. | 313 cases with integers, booleans, floats, strings, `None`, nested lists, dictionaries, tuples, sets, frozen sets, bytes, and complex numbers. Exact ordered list under the numeric comparison rule. Custom classes and integer subclasses are not exercised. |
| P023 `strlen` | Any Python string. Return Python's character count: Unicode code points, not UTF-8 bytes or grapheme clusters. Whitespace, embedded NUL, combining characters, and lone surrogates count. | 164 cases, including empty strings, emoji, combining marks, ZWJ sequences, controls, and a 30,000-character string. Exact integer. |
| P032 `find_zero` | A nonempty, even-length list of finite real coefficients, with a nonzero final coefficient. Coefficients are in ascending degree order, as the supplied `poly` implementation shows. The polynomial therefore has odd degree. **Any finite real root** is accepted; the cubic example does not mandate the smallest root. Mutating coefficients is permitted. | 132 polynomials of degrees 1, 3, 5, 7, and 9, with either leading sign, zero terms, zero/repeated/multiple roots, fractional coefficients, scaled coefficients, and roots outside small fixed brackets. For returned `r`, divide coefficients by `max(abs(coeff))`, evaluate residual `p(r)` and bound `B=sum(abs(normalized_coeff[i])*abs(r)**i)` by Horner's method, and require finite values and `abs(p(r)) <= 1e-7 * max(1, B)`. This scale-aware residual allows normal floating-point error without requiring agreement with one selected root. |
| P039 `prime_fib` | Positive integer `n`, indexed from one. Fibonacci values 0 and 1 are not prime. Count Fibonacci values that are prime, rather than Fibonacci numbers at prime indices or ordinary primes. | 13 calls cover every `n` from 1 through 10, with repeated and out-of-order queries. Expected values are independently generated with exact trial-division primality tests. Larger indices are not tested because even reasonable trial division becomes disproportionately expensive. Exact integer. |
| P052 `below_threshold` | Lists of finite real numbers and integer thresholds. Every element must be strictly below the threshold. The empty list satisfies the condition. Negative values and thresholds are allowed. | 640 cases with exhaustive short lists, equality, a single violating element in different positions, fractions, negatives, and large integers. Exact boolean. |
| P063 `fibfib` | Nonnegative integers, with bases `0, 0, 1` and the stated three-term recurrence. | 45 calls cover 0–35 and several larger indices through 300, plus repeated queries. Exact big-integer recurrence values. This rejects ordinary Fibonacci, wrong bases, floating approximations, and impractical uncached recursion while allowing iterative and memoized solutions. |
| P076 `is_simple_power` | Interpreted on **positive integer** `x` and base `n`, with a **nonnegative integer** exponent. Thus 1 is a power of every allowed base, and the only power of base 1 is 1. Zero/negative bases, nonpositive `x`, fractions, and negative exponents are excluded because the statement does not resolve their domain; this also agrees with all examples and the supplied implementation. | 1,129 cases: exhaustive small positive inputs, base 1, exact powers and their immediate neighbors, large bases, and powers beyond binary-float integer precision. Exact boolean, with an integer-division oracle. |
| P099 `closest_integer` | Finite decimal numeric strings, including signs, surrounding whitespace, leading zeros, fractional notation, and scientific notation. Round to nearest integer, breaking exact halves away from zero. Invalid strings and NaN/infinity are excluded. | 709 cases covering both signs, even/odd ties, just above/below half boundaries, and random decimals. The oracle uses `Decimal` with `ROUND_HALF_UP`. Test strings avoid values where float parsing would change which side of a half boundary the exact decimal occupies, allowing conventional float-based solutions. Exact integer. |
| P102 `choose_num` | Interpreted on positive **integer** endpoints, consistent with the examples and supplied implementation. The interval is inclusive. Reversed endpoints give -1, as do singleton odd endpoints. Fractional endpoints and nonpositive endpoints are not tested. | 1,390 cases: all endpoint pairs from 1–35, random pairs, singleton intervals, reversed ranges, and very large endpoints with short spans. Exact greatest even integer or -1. |
| P112 `reverse_delete` | Two arbitrary strings. Treat `c` as a set of case-sensitive characters; remove every occurrence of each from `s`, preserving the order of all others. Check the resulting string for palindrome equality. Empty and one-character results are palindromes. | 570 cases with exhaustive short strings, repeated removal characters, empty inputs, original/result palindrome differences, punctuation, controls, case distinctions, and Unicode. Exact `(string, boolean)` tuple. |
| P123 `get_odd_collatz` | Positive integer starts. Include the initial value if odd, include terminal 1, and stop at the first 1. Use exact integer halving. Return the odd terms sorted in increasing order. | 289 terminating cases: starts 1–180, powers of two, known longer trajectories, random starts, and starts above `2**53`. The oracle directly generates the sequence with integer arithmetic. Since these trajectories never repeat before 1, set-based and list-based solutions both work. Exact ordered list. |
| P124 `valid_date` | Any string is a testable input. Valid strings have exactly ten characters: two ASCII digits, `-`, two ASCII digits, `-`, four ASCII digits. No trimming or alternate separators. Months are 1–12; days use the stated month limits, with **29 days in February every year**. April has 30 days. No year restriction beyond four digits is stated, so `0000` is allowed. | 953 cases: all months 0–13 and days 0–32 for two years, every month boundary, February 29 in non-leap years, April 30, malformed widths/separators, bad year text, whitespace, Unicode digits, and controls. Exact boolean. Gregorian leap-year validation would incorrectly strengthen the stated rules. |
| P126 `is_sorted` | Lists of nonnegative integers. Order is nondecreasing. Each distinct value may appear **at most twice**, as the examples clarify "more than 1 duplicate". Empty and singleton lists are valid. | 1,278 cases: exhaustive lists up to length six over three values, pairs versus triples, descending steps, zero, large integers, and random sorted/unsorted lists. Exact boolean. |
| P127 `intersection` | Each argument is a pair of integers with `start <= end`; endpoints may be negative. Intersection length is geometric `min(end)-max(start)`, **without adding one**. Empty intersections, touching endpoints, and lengths 0 or 1 are not prime. | 1,185 cases: every pair of small valid intervals, containment, equal intervals, touching/disjoint intervals, translated intervals, prime lengths, squares and other composites, and huge coordinates with small lengths. Exact uppercase `"YES"` or `"NO"`. |
| P128 `prod_signs` | Lists of integers of either sign, including zero and large integers. Empty lists return `None`. Otherwise return the sum of absolute values times the product of signs; any zero forces a zero result. | 968 cases: exhaustive short arrays, negative-count parity, zeros in different positions, large magnitudes, and random arrays. Exact numeric result or `None`, with those two outcomes kept distinct. |
| P135 `can_arrange` | Lists of distinct ordered finite numbers; integers and representative fractions are tested. Return the greatest **zero-based index** `i >= 1` with `arr[i] < arr[i-1]`. Empty, singleton, and fully increasing lists return -1. No sorting or rearrangement is requested. | 1,080 cases: every permutation through length six, multiple descents, last-position descents, negative/fractional/large values, and random distinct arrays. Exact integer. |

## Reference discrepancies

Two files described as correct references contradict their task statements:

- **P032:** the supplied implementation returns `3` for `[1, 2]`, for which
  the polynomial is `1 + 2*x` and the root is `-0.5`. It reverses/pops
  coefficients and repeatedly squares an accumulator instead of finding a root.
  The grader therefore rejects it. An independent bracket-expansion/bisection
  solution passes; a solution selecting root `3` for the example cubic also
  passes, confirming that root selection is unrestricted.
- **P124:** the supplied month table assigns only 29 days to April, so it
  rejects `04-30-2021`. The statement explicitly allows April 30; the grader
  rejects that implementation. Its use of `isdigit()` also accepts some
  non-ASCII numerals, whereas the format policy here requires ASCII digits.

The other 18 supplied reference programs pass. These discrepancies were not
used to weaken the stated correctness requirements.

## Validation performed

Run `python3 -m unittest -v test_verifier` from this directory.

- All 20 independently written correct programs pass.
- All 44 targeted wrong programs fail, including strictness mistakes, wrong
  recurrence bases, boolean filtering, float-log power tests, banker's rounding,
  Gregorian date validation, inclusive-point interval length, and first-descent
  selection.
- Alternate valid roots and mutation of input lists pass.
- Missing functions, syntax errors, exceptions, early exits, wrong result types,
  malformed API arguments, and oversized results fail.
- Python printing and descriptor-level stdout writes do not corrupt results.
  Repeated calls remain independent.
- Both an import-time busy loop and a sleeping function time out as `FAIL`;
  an ordinary valid call succeeds afterward. The complete local regression run
  took approximately 20 seconds, including both timeout tests.

The available workspace interpreter is Python 3.10.12, and NumPy is not
installed. No packages were installed. Validation ran on that interpreter; the
implementation uses standard-library APIs also available on the specified
Linux/Python 3.12 environment. NumPy scalar compatibility is implemented but
could not be exercised locally.
