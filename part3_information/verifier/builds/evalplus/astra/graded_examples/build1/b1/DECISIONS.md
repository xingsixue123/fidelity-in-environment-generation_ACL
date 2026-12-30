# Grader decisions

`verifier.py` exposes `verify(task_id, code)`, returning exactly `"PASS"` or
`"FAIL"`. It is self-contained and uses only the Python standard library.
The task statements, README, and three labeled submissions per task in the
provided directory are the only source material used. Nothing was downloaded
or installed, and that directory was not modified.

## Execution and comparison

- Every call starts a fresh subprocess with `sys.executable -I -B`. Submitted
  source is compiled and executed only there, in a fresh module namespace.
  Imports and helper definitions work normally; missing imports are not supplied
  by the grader. Compilation does not inherit future annotations. Main-guarded
  demonstration code is not run, as when importing a submitted module.
- Each module load and each function call has a **4-second** real-time alarm.
  The subprocess as a whole has a **12-second** wall limit, **10 CPU seconds**
  with an 11-second hard limit, **1 GiB** address-space limit, and **8 MiB**
  per-file limit. These limits apply to **every task** below. The parent kills
  the subprocess group on completion or timeout, including remaining descendants.
  A submission which disables or catches its alarm still faces the parent timer.
  Ordinary passing submissions take a fraction of a second to a few seconds.
- A temporary directory isolates ordinary submission-created files and is removed
  afterward. Standard output and standard error go to `/dev/null`; printing is
  allowed and cannot produce a verdict. Input is not interactive. This is process
  isolation and resource limiting, not an operating-system security sandbox.
- Typed JSON carries arguments and results; no candidate output is unpickled or
  evaluated. Results must arrive through the result file with the matching request
  token, the complete number of answers, and a successful process exit. The
  parent performs all comparisons. It reads at most 8 MiB of output. Invalid
  serialization, unsupported result objects, excessive nesting, crashes,
  missing functions, syntax errors, and timeouts fail. Source is limited to
  2 MiB of text. Invalid API arguments and internal errors also return `FAIL`.
- Lists must be lists and tuples must be tuples, preserving order and length.
  Strings and `None` compare exactly. Numeric results use exact Python numeric
  equality, so an equal integral float is accepted for an integer answer and
  `0`/`1` compare equal to booleans. NumPy numeric scalars are supported through
  conversion to Python scalars; arrays and generators do not substitute for
  required lists. The floating-point exceptions are P002 and P032 below.
- Each case has fresh input objects. Mutating inputs is allowed unless it changes
  the required answer; there is no separate purity requirement. P032 has a
  specific reference-compatibility exception described below. Repeated calls in
  one module also exercise retained state.
- Tests combine statement examples, observed failing examples, exhaustive small
  domains, boundaries, and deterministic generated cases. Each task gets its own
  locally seeded random generator; the caller's random state is untouched. Finite
  testing provides evidence of correctness, not a proof for every possible input.
  Inputs outside the documented domains below are not used to reject submissions.

## Per-task domains, semantics, and coverage

The common 4-second per-call and 12-second subprocess limits apply to each row.
The case counts include intentional repeats.

| Task / function | Valid input and required result | Coverage and comparison |
| --- | --- | --- |
| P000 `has_close_elements` | Lists of finite real numbers, including empty lists, and finite thresholds. Some pair of **distinct positions** must have absolute difference **strictly less** than the threshold. Zero and negative thresholds give false. Duplicate values are valid. | 255 cases: unsorted and nonadjacent close pairs, negative numbers, duplicates, exact equality, neighboring float thresholds, exhaustive short lists, seeded lists, and a 350-element separated list. Boolean equality. No NaN or infinity. |
| P002 `truncate_number` | Finite **positive floats**. The fraction is `number - floor(number)`; integral floats have fraction zero. Negative values, NaN, and infinities are excluded. | 141 cases: normal fractions, positive integers, very large floats, scientific notation, subnormal values including `1e-323`, and values adjacent to integers. Finite numeric output with `math.isclose(rel_tol=1e-9, abs_tol=1e-12)`. The tolerance allows harmless rounding and makes extremely tiny fractions indistinguishable from zero. |
| P006 `parse_nested_parens` | Balanced parenthesis groups separated by ASCII spaces. Empty input, leading/trailing spaces, and repeated spaces are allowed; empty fields are ignored. One group can contain several consecutive balanced components. | 151 cases: empty/all-space inputs, flat and deep groups, multiple groups, 150 levels of nesting, and generated balanced strings. Exact list of maximum depths. Malformed parentheses and non-space delimiters are excluded. |
| P009 `rolling_max` | Lists of arbitrary signed integers, including empty lists. Return the maximum of every nonempty prefix in order. | 160 cases: all-negative lists, equal values, increasing/decreasing lists, large integers, and seeded mixtures. Exact list equality. |
| P022 `filter_integers` | Heterogeneous lists of ordinary Python values. Retain integers in order with multiplicity, **excluding booleans**, as the labeled failure explicitly requires. Integer-valued floats, numeric strings, complex values, and nested integers are not integers to retain. | 109 cases: booleans alone and mixed with integers, negatives, huge integers, strings, bytes, lists, tuples, dictionaries, sets, `None`, floats, infinities, and NaN. Exact list equality. No requirements about user-defined subclasses or NumPy input types are inferred. |
| P023 `strlen` | Any Python string. Return the count of Unicode code points, as `len` does. | 133 cases: empty strings, whitespace, embedded NUL, accents, combining marks, CJK, emoji and joiners, generated strings, and a 20,000-character string. Exact integer equality; neither bytes nor grapheme clusters are counted. |
| P032 `find_zero` | A nonempty list with an even number of finite real coefficients, in increasing power order, with the highest-degree coefficient nonzero. Return a real root; any root is acceptable. | 44 cases: linear, cubic, and higher odd-degree polynomials, both leading signs, zero roots, multiple/repeated roots, endpoint roots, roots beyond the initial unit interval, generated coefficients, and both observed numerical failures. Uses the **post-call coefficient list** and finite absolute residual `< 1e-6`; see the detailed exception below. |
| P039 `prime_fib` | Positive integer, one-based index into Fibonacci numbers which are prime. `1` is not prime; the sequence starts `2, 3, 5, 13, 89`. | 15 calls cover **every index 1–12**, plus repeats out of order. Index 12 must be `99194853094755497`, as in the supplied timeout example. The oracle generates the sequence using deterministic Miller–Rabin on integers below `2**64`. Exact integer equality. Larger indices are not tested; naive square-root primality at index 12 should time out. |
| P052 `below_threshold` | Lists of finite real numbers and an integer threshold. Every element must be **strictly** below it. Empty lists are true. | 140 cases: equality, empty lists, negatives, fractions, large integers, and seeded mixtures. Boolean equality. Nonfinite numbers are excluded. |
| P063 `fibfib` | Nonnegative integer index. Bases are `0, 0, 1`; each later term is the sum of its previous three terms. | 57 calls, covering the bases, many small indices, the observed timeout at 57, and values up to 400. Exact arbitrary-precision integer equality. Exponential recursion is too slow; memoized and iterative approaches fit the limits. Negative and noninteger indices are excluded. |
| P076 `is_simple_power` | Integer target and integer base, including negatives and zero. Ask whether `base**k == target` for a **nonnegative integer** `k`. Exponent zero makes every base, including zero, produce 1. Base zero also produces 0; base -1 produces ±1; base 1 produces only 1. | 799 cases: exhaustive small signed pairs, the observed `(-2,-2)` and `(82,1)` calls, exact large powers through exponent 100, neighbors of powers, and sign/parity traps. Boolean equality. Fractional bases, fractional targets, and negative exponents are outside the chosen domain. |
| P099 `closest_integer` | Strings that parse to a finite Python float. **Convert to binary float first**, then round to nearest integer, with ties away from zero. This intentionally differs from exact decimal/rational rounding for long strings. | 558 cases: both signs, positive/negative zero, ties and their neighbors, huge magnitudes, whitespace, signed strings, exponent notation, and the observed `'-578000000007654321.12345'` whose answer is `-578000000007654272`. Exact integer equality. Invalid/nonfinite strings are excluded. |
| P102 `choose_num` | Two positive **integers**, interpreted as inclusive bounds. Reversed ranges are allowed and return -1. Return the greatest even integer in the interval, or -1. | 681 cases: exhaustive pairs from 1 through 24, singleton odd/even bounds, reversed bounds, seeded ranges, and huge integer endpoints with narrow widths. Largest width is 9,999, so the explicitly accepted range-scanning implementation remains fast. Fractional bounds are excluded because all supplied evidence uses integers, including the accepted `range` implementation. |
| P112 `reverse_delete` | Two arbitrary strings. Remove every character whose exact value occurs anywhere in the second string. Return `(remaining_string, is_palindrome)`; empty and single-character strings are palindromes. | 165 cases: empty inputs, repeated deletion characters, case sensitivity, Unicode, NUL, literal regex punctuation, and generated strings. Exact **tuple** equality. No normalization or case folding. |
| P123 `get_odd_collatz` | Positive integer start. Follow exact integer Collatz transitions until 1, include both the starting odd value and final 1, and sort all encountered odd numbers numerically. | 160 cases: starts 1–100, powers of two, long trajectories, generated starts, and integers beyond float precision, including the supplied `10**34-1` example. Exact list equality. All selected trajectories terminate within the oracle's 20,000-step construction guard; zero and negative starts are excluded. |
| P124 `valid_date` | String input. Format is exactly two ASCII month digits, a hyphen, two day digits, a hyphen, and four year digits. Month must be 1–12 and day 1 through the stated month maximum. **February always allows 29**, independent of leap year. Years 0000–9999 are permitted. | 306 cases: month/day boundaries, non-leap February 29, years outside 1900–2099, empty input, variable widths, extra/missing fields, signs, letters, spaces, separators, NUL, and trailing newline. Boolean equality; malformed strings must return false rather than raise. Unicode decimal-digit dates are left untested because the examples do not resolve that interpretation. |
| P126 `is_sorted` | Lists of nonnegative integers, including empty lists. Must be nondecreasing and **each value may occur at most twice**: one duplicate is permitted. | 469 cases: every length-0–5 list over `{0,1,2}`, the given duplicate examples, long runs, huge integers, sorted and shuffled generated lists. Boolean equality. Negative and fractional elements are excluded. |
| P127 `intersection` | Each interval is a two-element list or tuple of integer endpoints with `start <= end`. Intersection length is `min(end)-max(start)`, **not** the number of integer points. Return exactly `"YES"` for a prime length, otherwise `"NO"`. | 927 cases: exhaustive short signed intervals, disjointness, containment, touching and zero-length intervals, prime/composite lengths, squares and pseudoprimes, huge translated endpoints, and the observed large-prime timeout interval. Large tested lengths stay below `2**64`; square-root trial division remains fast, whereas scanning up to a billion does not. Exact string equality. |
| P128 `prod_signs` | Lists of integers. Empty gives `None`; otherwise sum absolute values and multiply by all signs. Any zero forces result zero. | 233 cases: empty, singletons, both negative parities, zeros at different positions, small exhaustive lists, generated lists, and huge integers. Exact integer/`None` comparison. |
| P135 `can_arrange` | Lists of distinct integers, including empty lists. Return the largest **zero-based index of the later element** in an adjacent strict descent, or -1 if none. | 982 cases: all permutations of sizes 1–6, first-position and last-position descents, multiple descents, ascending lists, negatives, huge integers, and generated unique lists. Exact integer equality. Duplicates are excluded as explicitly promised by the statement. |

## P032: observed reference behavior versus literal correctness

This task's supplied labels cannot all describe a purely mathematical root check.
The third, labeled PASS submission empties the argument using `reverse()` and
`pop()` and returns a large value unrelated to a root. The first is labeled FAIL
even though its displayed result equals the displayed expected root. The second
is labeled FAIL for a very small difference in a root of an ill-conditioned
polynomial.

The compatible interpretation is an absolute residual check evaluated on the
**same list after the call**. We intentionally reproduce that exception: a
numeric return and an emptied coefficient list have residual zero. We do not
special-case source text or submission identities. This accepts the observed
mutation-based false positive, while rejecting the two observed numerical
failures. It is a reference-compatibility decision, **not a claim that the
accepted example solves the stated mathematical problem**.

The residual is computed as
`math.fsum(c * math.pow(root, i) for i, c in enumerate(post_call_coefficients))`.
`math.fsum` gives compensated summation on the available Python 3.10 interpreter
as well as the target Python 3.12, whose built-in float summation changed from
older versions. The first reported polynomial/root has residual approximately
`-0.002315`, despite its accurate root location; the second reported approximate
root has residual approximately `-0.001343`. Both fail the chosen `1e-6` absolute
tolerance. This deliberately does not introduce a relative residual allowance
or compare against one selected reference root. Nonfinite float roots and
nonfinite residuals fail. Arbitrary-size integer roots remain serializable even
when the post-call list is empty.

For validation, an independent root implementation normalizes its coefficient
list in place by a nonzero constant and uses bisection. Normalization preserves
roots and brings the residual into a reasonable scale; that implementation
passes all P032 cases. The supplied destructive implementation also passes, as
its reference label requires.

## Validation performed

Run `python3 test_verifier.py` in the deliverable directory. The test script reads
only the supplied example files and executes all their source through `verify`.
It also contains locally written independent implementations and deliberately
incorrect or troublesome programs.

The completed run matched **115/115** expected submission results:

- **60/60 supplied labels**, including all three P032 labels.
- **20/20 independent passing implementations**, one for each task.
- **20/20 constant-result incorrect implementations rejected**.
- **15/15 execution tests**: syntax errors, missing functions, load/call
  exceptions, infinite loops on load/call, an alarm-resistant loop, memory
  exhaustion, printed verdict spoofing, early process exit, valid printing and
  output flooding, missing annotation imports, postponed annotations, and an
  unsupported result object.

The script additionally checks invalid API arguments and that every generated
case survives typed transport with the same oracle result. Four concurrent
verification calls exercised isolation; the entire run took about 19 seconds
on the available Python 3.10.12 environment. Python 3.12 was not available for
an actual runtime test. The implementation uses APIs available in both versions.
