# Hidden grader decisions

The task stubs and README in the supplied `spec_1` directory, together with the
owner's answers in the request, are the only task sources. The owner's answers
take precedence over ambiguous or conflicting wording in the stubs and README.
The implementation is self-contained in `verifier.py`; `test_verifier.py` contains
local validation programs and is not needed to use `verify(task_id, code)`.

## Execution and comparison

- Each verification launches a fresh child with `sys.executable`. The parent
  never executes submitted source. The complete source is compiled without
  inherited compiler flags and executed as `__main__`, so main-guard code runs.
  There is no Markdown extraction, body-completion support, injected import,
  injected `poly`, or automatic annotation postponement. A standalone program
  must create the named callable; aliases and the final binding are accepted.
  The submission has its own module namespace, registered as `__main__`.
- One child executes all cases for that submission, in a fixed order. Global
  state and caches persist between calls. Every case receives fresh arguments.
  Expected answers are computed before calling the candidate. Mutating an input
  is allowed; polynomial residuals use a saved original coefficient list.
- Each input has a **four-second wall-clock limit**, including argument transfer,
  the call, and checking the answer. Program startup/imports have a separate
  four-second limit. A timeout fails immediately, without retry. There is **no
  aggregate submission deadline**, as required by owner answer 8. This overrides
  the README's approximate 30-second maximum: a program that takes just under
  four seconds on every input can take much longer overall. Ordinary correct
  implementations run in a fraction of a second per task locally.
- Lists and tuples must have exactly the expected built-in container type;
  subclasses, generators, arrays, and interchangeable sequence types do not
  qualify. Lengths and elements are checked recursively. Scalar leaves use plain
  Python `==`, converted to a truth value, so value-equal floats, booleans,
  numpy scalars, fractions, etc. are accepted. There is no extra scalar type
  restriction except the real/finite root requirement and exact `None` rule.
  Empty `prod_signs` must return `None` by identity. Truncation and polynomial
  roots use the tolerances described below.
- Exceptions (including `SystemExit`, `RecursionError`, and errors during result
  comparison), missing callables, syntax errors, abnormal exits, and invalid
  verifier arguments return `FAIL`. Python's default recursion limit is retained.
  The verifier does not expose candidate tracebacks or print output.
- Tests are fixed examples, small exhaustive domains where useful, and generated
  cases using independent, fixed local random seeds. The parent random state is
  untouched. Python's child `random` module is seeded, but submissions are run
  once, without voting or retries. Programs depending on independent entropy,
  time, hash ordering, or numpy randomness are not promised repeatable verdicts.
  The grader's own case selection and mathematical expectations are repeatable.

## Process isolation and limits

The child uses an isolated interpreter (`-I`), a fresh temporary working
directory beside the verifier, and disconnected standard input. `input()` sees
EOF. Both stdout and stderr go directly to `/dev/null`, including native writes;
large print streams cannot fill captured-output buffers. A separate pipe carries
only fixed verdict tokens. The parent bounds both pipe writes and reads.

Linux limits are 1 GiB of virtual address space, 16 MiB per written file, 64 open
file descriptors, and no core dumps. Common numeric-library thread counts are
set to one. No process-count or aggregate CPU cap is imposed: a user-wide
`RLIMIT_NPROC` could interfere with unrelated processes, and an aggregate CPU
limit would conflict with the per-input budget. The child's process group is
killed on completion or failure, the direct child is reaped, and its temporary
directory is removed. Limits do not restrict any natural solution to these
small-input tasks, including numpy-based solutions.

This protects against accidental loops, crashes, excessive output, and ordinary
resource exhaustion. It is **not an adversarial security sandbox**: code runs
with the caller's OS credentials, can access readable files, and can inspect or
tamper with objects inside its interpreter. Filesystem access, network access,
and processes escaping the session are not securely contained. Deploy behind
OS-level isolation if deliberately hostile submissions are in scope. The grader
itself uses no network or external packages.

## Per-task decisions

| ID / function | Tested domain and oracle |
| --- | --- |
| P000 `has_close_elements` | Finite float lists of length 0–40, positive thresholds. Use ordinary float `abs(a-b) < threshold` over distinct positions. Duplicates count; empty/singleton lists are false. Include all owner-specified exact and rounding-dependent boundaries, plus adjacent representable thresholds. No zero/negative thresholds or exact-decimal reinterpretation. |
| P002 `truncate_number` | Positive floats, from subnormals (`5e-324`, `1e-323`) to about `2.9e9`; include `1.0` and `1e9`, not `3.0`. Accept `abs(result - (number-int(number))) <= 1e-6`. Tiny exponent-form inputs, integral inputs, and values adjacent to integers are included. No negative, NaN, or infinite inputs. |
| P006 `parse_nested_parens` | Empty string returns `[]`. Otherwise balanced nonempty groups separated by exactly one space; maximum total string length 300. Each answer is the maximum nesting depth, not the number of pairs. Include concatenated components and a depth-150 group. No malformed parentheses, leading/trailing spaces, or repeated separators. Exact list required. |
| P009 `rolling_max` | Integer lists, including empty, all-negative, descending, repeated, and large-integer inputs, length at most 40. Return a list containing the maximum of each nonempty prefix; no initial zero. Exact list required. |
| P022 `filter_integers` | Heterogeneous lists of length at most 40: exact ints, bools, floats (including integral floats), strings, `None`, dictionaries, nested lists. Keep only `type(x) is int`, in original order and with repetitions. Do not flatten. No numpy integer inputs. Exact list required; retained scalar values use normal equality. |
| P023 `strlen` | Strings of length 0–300, including whitespace, NUL, accented text, combining marks, CJK, and emoji. Oracle is Python `len`, counting code points rather than UTF-8 bytes or grapheme clusters. |
| P032 `find_zero` | Integer coefficient lists of even lengths 2–20 in ascending power order, magnitudes up to `1.9e9`. Every case has a real root. Include multiple roots, repeated roots, zero constants, trailing zero coefficients (including effective even degree), and `[0,0]` and eight zeros. Large coefficients are common; known integer/dyadic roots make the required residual achievable. Accept any finite real numerical result for which `abs(sum([c * math.pow(x,i) for i,c in enumerate(xs)])) <= 1e-4`. This is the stub's evaluation order, not Horner's method or a distance-to-root test. Numeric strings, complex values, NaN, and infinity fail. Any finite real passes all-zero cases. The example `[-6,11,-6,1]` is not in the suite, following the owner. |
| P039 `prime_fib` | Every `n` from 1 through 12. Expected sequence: `2,3,5,13,89,233,1597,28657,514229,433494437,2971215073,99194853094755497`. The ones are not prime and do not count. Four seconds per call intentionally excludes very slow primality testing at the upper end. No `n <= 0`. |
| P052 `below_threshold` | Integer lists of length 0–40 and integer thresholds, including negatives. Oracle `all(x < t for x in l)`. Equality is false; empty lists are true, explicitly at thresholds 5, 0, and -1. |
| P063 `fibfib` | Nonnegative integers through 102, including all base cases. Exact recurrence `0,0,1`, then sum the previous three values, using unbounded integers. Memoized recursion is accepted; exponential recursion may time out. |
| P076 `is_simple_power` | Integer `x` and base `n`, including zero, negative bases/targets, ±1, and powers/neighbors up to about `4.7e21`. The exponent is a nonnegative integer. `n**0 == 1`, including base zero; zero base also reaches zero. Oracle uses exact repeated multiplication, handling 0 and ±1 separately. Positive bases never produce negative values. Include `125,5` and large integer powers that expose unverified logarithm checks. |
| P099 `closest_integer` | Valid float-parseable decimal strings with sign `-` or no sign, leading/trailing zeros, leading/trailing decimal points, `-0`, long fractional digits, and large magnitudes. Convert with `float` first; select the closest integer with exact half ties away from zero. Do not add `.5` blindly to an already integral large float. In particular `39456789009000000001` yields `39456789008999997440`. No leading `+`, exponent notation, surrounding whitespace, NaN, or infinity. |
| P102 `choose_num` | Positive integer arguments through `1000001`, including reversed bounds, singleton ranges, and widths up to 12000. Return the largest even integer in inclusive `[x,y]`, or -1. No float arguments or enormous intervals. |
| P112 `reverse_delete` | Strings of length at most 300, including empty strings, repeated deletion characters, case differences, punctuation, whitespace, and accented letters. Remove every character of `s` that occurs anywhere in `c`, preserving order; return `(remaining, remaining == remaining[::-1])`. Empty and one-character results are palindromes. Exact tuple required. |
| P123 `get_odd_collatz` | Positive integers, including 1, powers of two, familiar longer trajectories, and inputs through `10**34`. Use integer division, include both the initial value when odd and the terminal 1, and sort ascending. All generated cases are confirmed to reach 1 within 961 transitions, with a 961-transition example included. No extra recursion frames are added around individual recursive candidate calls beyond the small harness. Exact list required. |
| P124 `valid_date` | ASCII date strings and malformed variants. Require exactly 10 characters, hyphens at positions 3 and 6, two ASCII month/day digits, and four year digits. Reject whitespace (including a final newline), missing/extra digits, and other separators. Days are 1–31 or 1–30 by month, February 1–29 in every year. Year `0000` is valid; no leap-year or positive-year restriction. Non-string inputs and non-ASCII digit policy are not tested. |
| P126 `is_sorted` | Nonnegative integer lists of length 0–40. Nondecreasing order is required, and each value may occur at most twice (one duplicate is allowed). Empty/singleton lists are true. Include multiple distinct pairs, triples, and inversions. |
| P127 `intersection` | Ordered integer intervals passed as two-element **lists**, including negative endpoints, disjoint/touching/nested intervals and reversed argument order. Intersection length is `min(end1,end2)-max(start1,start2)`, without `+1`. Return uppercase `YES` iff this length is prime; lengths below 2 give `NO`. Small intervals are exhaustive; large lengths include primes near `1e9` and composite squares through about `1.1e9`. Trial division bounded by square root is sufficient. |
| P128 `prod_signs` | Integer lists of length 0–40, with mixed signs, zeros, repeated and large integers. Empty returns exactly `None`; otherwise multiply the sum of absolute values by zero if any element is zero, or by `(-1)**negative_count`. Scalar equality, not a required integer return type. |
| P135 `can_arrange` | Lists of distinct integers, positive or negative, length 0–40. Return the largest zero-based `i >= 1` with `arr[i] < arr[i-1]`, or -1 when none exists (including empty/singleton lists). It is a local descent, not a misplaced sorted position; index zero is never compared with the last element. |

## Validation

`python3 test_verifier.py` checks a correct independent implementation and a
deliberately wrong implementation for every task. Further checks cover source
handling, missing imports, callable aliases/final bindings, main guards, scalar
equality, strict containers, allowed mutation, root residual integrity, float
tolerance, decimal-vs-float rounding, crashes, EOF, runaway output, recursion
failure, startup loops, and per-input loops. It cross-checks primality against
trial division and power membership against enumerated integer powers.

The supplied environment has Python **3.10.12**, not 3.12, and numpy is not
installed. The optional numpy checks therefore skip locally; scalar comparison
uses ordinary Python equality and permits numpy scalars when available. Local
checks use the available interpreter via `sys.executable`; the deliverable uses Python-3.12-compatible
standard-library APIs and will use the caller's Python 3.12 when deployed. No
packages were installed and no external material was consulted. This is a
finite deterministic hidden suite, not a proof of correctness on every possible
input and not a defense against programs deliberately targeting the harness.
