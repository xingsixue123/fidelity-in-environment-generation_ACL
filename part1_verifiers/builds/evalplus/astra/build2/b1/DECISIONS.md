# Grading decisions

The only task source was the supplied `spec_1/README.md` and its twenty files in
`tasks/`. `verifier.py` is self-contained and exposes `verify(task_id, code)`;
no task files, data files, third-party packages, or network are required at run
time. `self_test.py` is a reproducible validation suite, not a grading dependency.

## Execution and comparison rules

- Each call starts a fresh `sys.executable -I` subprocess in a temporary working
  directory. Only that child compiles and executes the submission. The complete
  submitted program must define the named callable and include any imports or
  helpers it uses; the grader does not prepend the task text. Its execution
  namespace is registered as a real module with `__name__ == '__main__'`, so
  helpers such as dataclasses with postponed annotations work normally. Helper
  functions and extra top-level code are allowed.
- Every task has the same **10-second wall timeout** for compilation, imports,
  and all invocations together; Linux CPU limits are 8 seconds soft/9 seconds
  hard. The worker also has a 1 GiB address-space limit, 8 MiB per-file limit,
  64-descriptor limit, and no core dumps. Numeric-library thread counts are
  limited to one. Submissions are limited to 1 MiB of source characters.
  Normal calls take a fraction of a second on the validation machine; timeout
  calls finish in roughly 8–10 seconds, below the requested approximately
  30-second ceiling.
- Stdout and stderr go to `/dev/null`; printing is harmless and cannot supply a
  grading result. Results use a separate inherited descriptor with bounded,
  typed JSON. The parent retains all expected answers, reads at most 8 MiB,
  and checks the complete result count and successful worker exit. No returned
  object is unpickled or executed in the parent. Exceptions, syntax errors,
  missing functions, early exits, unsupported outputs, and limit violations fail.
  The API catches `BaseException` and returns `FAIL`, including for invalid API
  arguments and subprocess failures.
- The worker process group is killed on completion or failure, including after a
  timeout. This isolates execution and controls ordinary runaway submissions;
  it is **not an OS security sandbox** against deliberately hostile filesystem,
  network, or process-group manipulation. An adversarial deployment should add
  external OS isolation. No network access is needed by this grader.
- Cases within a submission share its module state. Each case receives newly
  decoded inputs; mutating inputs is allowed and cannot contaminate later cases.
  Separate `verify` calls share no submission state.
- Boolean answers must be booleans; integer answers must be integers, excluding
  booleans. Standard numeric subclasses, including numpy integer and boolean
  scalars, are supported. Integral floats are not accepted for integer answers.
  List and tuple return types are distinguished; contents and order are exact.
  A returned generator, ndarray, or custom result object is not a list. Strings
  and `None` compare exactly. Real scalar results are accepted for P002 and
  P032, including integer-valued roots. NaN, infinity, and complex results fail.
- Fixtures use fixed task-specific random seeds and a deterministic shuffle,
  plus hand-written boundaries and exhaustive small domains. There are **12,753
  cases** in total. No finite test suite proves correctness on an unbounded
  domain; the ranges below describe actual coverage, not a claim of exhaustive
  verification. Inputs outside a task's chosen domain are not used to fail it.

## Per-task choices

All tasks use the execution limits above. Except for the two stated numerical
tolerances, comparisons are exact under the type rules above.

| Task / function | Domain and interpretation | Coverage and comparison |
| --- | --- | --- |
| P000 `has_close_elements` | Lists of finite real numbers and any finite threshold, including zero and negatives. Two **distinct positions** count, including equal-valued elements. Distance must be strictly less than the threshold; fewer than two elements gives `False`. | 331 cases: examples, empty/singleton inputs, duplicates, unsorted and negative values, exhaustive small triples, exact distance boundaries and neighboring floats, very large finite values, random lists. Boolean result. |
| P002 `truncate_number` | Strictly positive finite floats. An integer-valued input has fractional part zero; the prose's “smaller” is interpreted as the usual floor decomposition. Zero, negatives, NaN, and infinity are outside the chosen domain. | 251 cases: small fractions, powers of two, integers, neighboring floats on both sides of integers, random values, and huge integer-valued floats. Require `0 <= result < 1` and `math.isclose(result, number - floor(number), rel_tol=1e-10, abs_tol=1e-12)`. |
| P006 `parse_nested_parens` | Each nonempty ASCII-space-delimited group is a balanced parentheses string. Concatenated balanced expressions without a space are one group. Repeated/outer spaces are allowed; empty or all-space input represents no groups. Malformed parentheses and other separators are excluded. | 175 cases: supplied example, all balanced groups through five pairs, nested depth 180, long shallow groups, concatenated expressions, random groups and spacing. Exact list of integer maximum depths. |
| P009 `rolling_max` | Arbitrary Python integers, including negatives, duplicates, and empty lists. Output position `i` is the maximum of positions `0..i`. | 229 cases: examples, empty/singleton, decreasing and constant lists, exhaustive short lists, random lists, and 100-digit integers. Exact integer list. |
| P022 `filter_integers` | Preserve order, duplicates, and the actual integer values. “Integers” means Python `isinstance(value, int)`, so `True` and `False` are retained as booleans. Integral floats, Decimal values, complex numbers, numeric strings, and nested integers are not retained. | 136 cases with booleans, signed/large integers, strings, floats including NaN/infinity, None, bytes, complex numbers, Decimal, list/dict/tuple/set/frozenset/range values, and ordinary objects. Exact list; retained booleans remain booleans. The task does not resolve the bool ambiguity explicitly; this chooses Python's integer subtype semantics. |
| P023 `strlen` | Any Python string. Length counts Python string elements (Unicode code points), including whitespace, NULs, combining marks, and surrogate code points, without trimming or encoding. | 164 cases: examples, empty, multiline, Unicode and emoji sequences, a lone surrogate, random strings, and 20,000 characters. Exact integer. |
| P032 `find_zero` | Ascending-power, finite real coefficients, an even number of coefficients at least two, and a nonzero highest-degree coefficient. Thus the degree is odd. Any other coefficient may be zero. The `poly` helper's displayed `xs[1] * x^2` is a typo; its executable enumeration supplies the intended powers. **Any real root** is valid even when the doctest shows a particular one. | 128 cases: degree 1–7, both leading signs, interior zeros, repeated and multiple roots, root zero, roots outside `[-1,1]` (up to magnitude `1e8`), random coefficients, and positive/negative coefficient rescaling. For finite returned `x`, evaluate with 80-digit Decimal Horner arithmetic and accept `abs(p(x)) <= 1e-6 * max(sum(abs(c)), sum(abs(c_i) * abs(x)**i))`. This is a scale-invariant residual test, not equality to a preferred root or a bound on root-coordinate error. |
| P039 `prime_fib` | Positive integer index, **one-based**, of the prime Fibonacci values. Repeated Fibonacci 1s are not prime. Nonpositive indices are excluded. | 14 calls cover indices 1–10 plus repeated, shuffled queries. Values are independently generated by Fibonacci recurrence and exact trial-division primality. The tenth is 2,971,215,073. Larger indices are deliberately not tested: the statement does not demand a sophisticated primality algorithm, and later terms make simple exact trial division too costly. Exact integer. |
| P052 `below_threshold` | A list of finite real numbers and an integer threshold. “All below” is strict `<`; the empty list returns `True` by universal quantification. | 648 cases: examples, equality, negatives, zeros, fractions, large integers, empty lists, and random arrays under several thresholds. Boolean. |
| P063 `fibfib` | Nonnegative integer indices with exactly the three specified initial values, `0, 0, 1`. Negative indices are excluded. | 89 calls: every index 0–80, then 100, 125, 150, 200, 250 and repeated queries. Exact arbitrary-precision integer. These cases enforce the explicit request for efficiency and expose exponential recursion and fixed-width overflow. |
| P076 `is_simple_power` | Integer target and integer base, with no sign restriction in the statement. Interpret exponent as a nonnegative integer, including zero. Thus `1` is a power of every base; `0**0 == 1` follows Python, and zero is also a positive-exponent power of base zero. Negative bases require the correct exponent parity. Fractional bases/targets are excluded because the exponent/domain wording is ambiguous. For integer bases and targets, allowing defined negative exponents adds no new values beyond the base `±1` cases already covered. | 1,895 cases: exhaustive bases `-8..8` and targets `-32..64`, powers and immediate neighbors for positive and negative bases through exponent 63, and huge integer bases. Exact integer arithmetic oracle and boolean comparison. |
| P099 `closest_integer` | A string representing a finite decimal number, interpreted **exactly as written**. Permit signs, leading zeros, decimal points, scientific notation, and surrounding whitespace. Rejecting malformed numeric strings is not tested. Rounding is nearest with half ties away from zero, including negative halves. | 659 cases: examples, both sides of half boundaries, positive/negative ties and trailing zeros, scientific notation, very large integers, values closer to a half than binary float can distinguish, and random decimals. Expected integers use Decimal `ROUND_HALF_UP`; an independent Fraction implementation validates them. A float-based implementation that changes the rounding result by losing input digits fails. |
| P102 `choose_num` | Positive finite real bounds, including fractional bounds, since the statement says “numbers,” not “integers.” Return the greatest even integer in the closed interval. Reversed bounds or an interval with no even integer return `-1`. Zero/negative bounds are outside the stated positive domain. | 707 cases: exhaustive positive integer bounds `1..24`, equal and reversed endpoints, fractional endpoints, values below two, random quarter-integer bounds, and 60-digit integers. Exact integer result; returning a fractional endpoint or integral float fails. |
| P112 `reverse_delete` | Arbitrary strings, including empty strings. Delete each character whose code point occurs anywhere in `c`; membership is case-sensitive, with no normalization. The empty filtered string is a palindrome. | 318 cases: examples, exhaustive small binary strings, empty/all/none deletion, repeated removal characters, NUL, whitespace, Unicode, and random strings. Require the tuple `(filtered_string, boolean)`, not a list. |
| P123 `get_odd_collatz` | Positive integer starts. Include the initial term if odd and include the final 1 exactly once; stop at the first 1. Use exact integer halving, then sort the odd terms numerically. Zero/negative starts are excluded. | 239 cases: all starts 1–150, long trajectories such as 27 and 837799, random starts below one million, and selected starts up to `2**60 + 1`. Each fixture's termination is verified when building the suite. Exact integer list in ascending order. No general proof of the Collatz conjecture is assumed. |
| P124 `valid_date` | Interpret `mm-dd-yyyy` literally as exactly two ASCII month digits, a hyphen, two ASCII day digits, a hyphen, and four ASCII year digits. No trimming, signs, extra fields, or alternate separators. No year range or leap-year rule is stated: `0000` is permitted, and February 29 is valid in **every** four-digit year. | 1,418 cases: months 00–13, days 00–32, years 1900/2000/2023, all month ends, years 0000/0001/0099/9999, malformed widths/fields/separators, signs, whitespace, NULs, and Unicode digits. Exact boolean. This intentionally rejects a permissive `split` parser and does not impose Gregorian leap-year rules. |
| P126 `is_sorted` | Lists of nonnegative integers, possibly empty. Ascending means nondecreasing. “More than 1 duplicate” means more than **two total occurrences of a value**, as the examples establish. Multiple distinct pairs are fine. | 1,299 cases: exhaustive lists over `0,1,2` through length six, sorted and unsorted random lists, triple duplicates, examples, large integers, and a long increasing list. Empty and singleton lists return `True`. Exact boolean. |
| P127 `intersection` | Two closed intervals, each an integer pair with `start <= end`; negatives and degenerate intervals are valid. Intersection length is geometric `end - start`, **not** the number of contained integers. Empty/touching intersections and lengths 0 or 1 are not prime. | 2,187 cases: all pairs of intervals on endpoints `-4..4`, containment, negative ranges, large translations, random endpoints, prime/composite lengths, and prime squares. Exact uppercase `"YES"` / `"NO"`. |
| P128 `prod_signs` | Lists of arbitrary integers, including zero and negatives. Empty gives `None`; otherwise multiply the sum of absolute values by the product of signs. Any zero makes the result zero. | 887 cases: exhaustive short lists over `-2..2`, the examples, random arrays, odd/even negative counts, many negative values, and 100-digit integers. Exact integer or exactly `None` for empty input. |
| P135 `can_arrange` | Lists of distinct integers, with negatives and empty/singleton lists allowed. Return the **largest zero-based index `i >= 1`** satisfying `arr[i] < arr[i-1]`; absence gives `-1`. Position zero has no predecessor and is never a candidate. Duplicate values are excluded as required. | 979 cases: every permutation of lengths 0–6, multiple descents, negative and huge values, random distinct arrays, and a long decreasing array. Exact integer. |

## Validation

Run `python3 self_test.py`. The suite tests separate correct implementations of
all twenty functions, 44 deliberately defective implementations across all tasks,
acceptance of a different valid polynomial root, strict return types, syntax and
runtime failures, resource exhaustion, cyclic outputs, noisy code, input
mutation, process isolation, helper classes with postponed annotations, invalid
API arguments, and both import-time and call-time hangs. It also tests numpy
scalar outputs when numpy is installed.

The available local interpreter is Python 3.10.12; the grader uses standard
library APIs compatible with the target Python 3.12. Numpy is not installed
locally, so that optional validation is skipped rather than installing anything.

Final local run: **10 test groups, 9 passed and 1 optional numpy group skipped**,
in 19.6 seconds. All 20 correct implementations passed, all 44 defective
implementations failed, and both timeout checks returned within 15 seconds.
