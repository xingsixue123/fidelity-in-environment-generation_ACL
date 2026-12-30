# Grader decisions

`verifier.py` exposes `verify(task_id, code)`, returning only `"PASS"` or
`"FAIL"`. It is self-contained and requires only the standard library. The
problem statements and the task owner's answers are the sole sources of task
semantics. Tests combine examples, boundary cases, and deterministic generated
cases; no test suite can prove correctness on an unlimited input domain.

## Submission execution

- Run the exact supplied source in a fresh subprocess of `sys.executable`, with
  `-I -u`. There is no fence extraction, body completion, import injection, or
  supplied `poly` helper. The submission's namespace contains normal module
  attributes and builtins, without the worker's imports or helpers.
- Execute as `__main__`: guarded self-tests run. This resolves the owner's open
  question in favor of ordinary program execution. Standard input is EOF, so
  `input()` raises. Standard output/error, including raw descriptor writes, go
  to `/dev/null` and cannot accidentally impersonate grading messages.
- After initialization, call the last object bound to the required name. Any
  callable is accepted, including builtins, aliases, and callable instances.
  Initialize once per verification and reuse that callable across test inputs.
- Each input has its own **4-second wall-clock limit**, with no retry. Startup
  also has a separate 4-second limit. A worker alarm and parent-side deadlines
  handle loops, blocked calls, and ordinary attempts to disable alarms. Timed
  work includes the call and result comparison. References take milliseconds,
  so the owner's `max(4 seconds, 4 × reference time)` is always 4 seconds here.
- There is **no cumulative submission deadline**. This follows the owner's
  explicit answer over the README's approximate 30-second ceiling. Ordinary
  solutions finish quickly and a hanging input fails in about four seconds;
  many independently slow but under-limit calls can exceed 30 seconds overall.
- Exceptions, including `SystemExit`, `RecursionError`, and memory errors, mean
  FAIL. An early process exit cannot PASS without completing every check. The
  normal recursion limit is retained. Post-grading `atexit` hooks do not run.
- Use a fresh temporary working directory alongside `verifier.py`, with 1 GiB
  address-space, 8 MiB per-file, and 64-open-descriptor limits; disable core
  dumps. Limit common numerical-library thread pools to one thread. Kill the
  worker's process group and remove temporary files on completion or failure.
  No user-wide process-count limit is imposed because it can affect unrelated
  jobs under the same Linux user. The deployment directory must be writable.
- This protects the grader from accidental loops, crashes, output, excessive
  allocations, and ordinary leftover subprocesses. It is **not a security
  sandbox** against deliberate filesystem tampering, introspection, protocol
  forgery, or escaped descendants. Such code needs OS-level containment. No
  network/filesystem security guarantee is claimed.
- Test inputs, order, and expected answers are reproducible, using local seeded
  generators. Run each case once. Candidate randomness is not seeded or retried;
  nondeterministic programs may receive different verdicts on different runs.
  Each verification gets a fresh process, and concurrent callers do not share
  candidate state. Invalid API arguments and infrastructure failures return FAIL.

## Values and mutations

Ordinary scalar results use Python `==`, interpreted as a truth value. Thus
`15.0 == 15`, `1 == True`, and NumPy integer scalars can pass. Lists and tuples
must have exactly the expected concrete container type and length; elements
are checked recursively using these rules. Subclasses, tuples, arrays, and
generators do not substitute for a required list. `prod_signs([])` requires
`is None`, regardless of an object's equality behavior.

`truncate_number` uses absolute error `<= 1e-6`. `find_zero` accepts a finite
real numeric result (including real standard-library/NumPy numeric scalars and
Decimal) only when the stub's exact evaluation expression satisfies:

```python
abs(sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])) <= 1e-4
```

Complex roots, NaN, infinity, overflow, and evaluation exceptions fail. Any
qualifying real root passes, including any evaluable finite real number for an
all-zero polynomial. There is no distance-to-root or stored-root comparison.

Expected results are computed in the parent before execution. Each input is
deserialized independently, and root coefficients are copied before the call.
Input mutation is allowed and cannot change the expected result. Intervals are
two-element **lists**. Tests do not enforce annotation presence or return
annotations.

## Per-task domains and coverage

General generated list lengths are at most 40 and string lengths at most 300.
Large integers are intentional only where relevant; there are no NaN/infinity
inputs. Explicit owner restrictions take precedence over broader readings of
the original docstrings.

| Task / function | Inputs and correctness rule |
| --- | --- |
| P000 `has_close_elements` | Finite float lists, including empty/singleton, duplicates, negatives, and unsorted lists. Thresholds are positive. Compare distinct positions using ordinary `abs(a-b) < threshold`, with exact boundaries, neighboring representable thresholds, and the owner's rounding-sensitive examples. No non-positive-threshold tests. |
| P002 `truncate_number` | Positive floats through about `2.9e9`, integer-valued `1.0` and `1e9`, values near integers, and exponent-notation/subnormal inputs down to `1e-323`. Expected `x-int(x)`, absolute tolerance `1e-6`. No negative inputs or `3.0` case. |
| P006 `parse_nested_parens` | Balanced nonempty groups separated by single spaces, plus the empty string. Return a list of maximum depths in input order; empty input gives `[]`. Includes adjacent balanced segments within one group, mixed depths, and depth 100. No malformed groups or repeated/outer spaces. |
| P009 `rolling_max` | Integer lists, including empty, decreasing, duplicate, all-negative, mixed-sign, and large-integer lists. Return the list of maxima of every nonempty prefix, preserving its length. |
| P022 `filter_integers` | Heterogeneous lists of JSON-representable values, with frequent booleans, integer-valued floats, strings, None, nested lists, and dictionaries. Keep only `type(v) is int`, in order, including duplicates. Do not descend into containers. No NumPy integers as inputs. |
| P023 `strlen` | Strings including empty, whitespace/control characters, accents, combining marks, CJK, and emoji. Expected Python `len`, counting code points rather than bytes or grapheme clusters. |
| P032 `find_zero` | Even-length integer coefficient lists of 2–20 entries; coefficients up to `1.9e9`. Includes general odd-degree polynomials, large coefficients, repeated/multiple real roots, trailing zero coefficients, actual even degrees with known real roots, `[0,0]`, and eight zeros. Constructed factors ensure real roots with achievable residuals. Residual-only comparison against original coefficients; no helper injection. The explicitly excluded example `[-6,11,-6,1]` is not used. |
| P039 `prime_fib` | Every `n` from 1 through 12, with repeated/out-of-order calls. Expected Fibonacci primes are generated using deterministic Miller–Rabin for integers below `2**64`; the twelfth is `99194853094755497`. The large case requires fast primality testing. No `n <= 0`. |
| P052 `below_threshold` | Integer lists and integer thresholds, including negatives, equality, and empty lists with thresholds `5`, `0`, `-1`. Return whether every value is strictly less than the threshold; empty means True. |
| P063 `fibfib` | Nonnegative indices through 102, including all three seeds `(0,0,1)`, intermediate values, and large exact integers. Compare the exact tribonacci recurrence value. Exponential recursion times out; ordinary memoized recursion fits the default stack. |
| P076 `is_simple_power` | Integer arguments, including zero, negatives, bases `-1`, `0`, `1`, positive/negative powers, and adjacent nonpowers. Exponents are nonnegative integers; in particular any `x == 1` passes, `(0,0)` passes, and negative bases alternate sign. Magnitudes reach approximately `4.7e21`; exact powers above `2**53` expose floating-log errors. |
| P099 `closest_integer` | Finite float-parseable decimal strings: signs, leading zeros, trailing dot, leading dot, negative zero, trailing zeros, half boundaries, and long digit strings. First convert with `float`, then choose the nearest integer with ties away from zero. Avoid introducing extra rounding by adding `0.5` to huge or boundary values. Includes the owner's `39456789009000000001 -> 39456789008999997440`. No leading plus, exponent notation, or surrounding whitespace. |
| P102 `choose_num` | Positive integer endpoints through `1,000,001`; singleton, reversed, both-parity, and ranges up to 12,000 wide. Return the largest even integer in the inclusive interval, or `-1`. No float inputs. |
| P112 `reverse_delete` | Case-sensitive strings, empty strings, duplicate removal characters, punctuation, Unicode, and palindromic/nonpalindromic remainders. Remove every character belonging to `c`; preserve order. Return exactly a tuple `(remainder, remainder == remainder[::-1])`. The empty string is a palindrome. |
| P123 `get_odd_collatz` | Positive integers including `1`, powers of two, long trajectories, and values above `2**53` through `10**34`. Integer Collatz arithmetic, terminating at `1`; return the ascending list of encountered odd integers, including `1` and an odd starting value. Tested paths are checked to terminate within 961 transitions, including one with exactly 961. No zero or negative inputs. |
| P124 `valid_date` | Strings with exactly `mm-dd-yyyy` syntax: fixed lengths, literal dashes, ASCII numeric fields in valid test cases, month `1..12`, and day `1..31/30/29` by month. Year value is unrestricted (`0000` is valid); February 29 is valid in every year. Reject zero day/month, impossible days, short/long fields, alternate separators, letters, signs, whitespace, newline, and NUL suffixes. Non-ASCII digit spellings are not tested. |
| P126 `is_sorted` | Lists of nonnegative integers, including empty/singleton. Must be nondecreasing and each distinct value may occur at most twice. One duplicate occurrence is allowed, as the examples specify. Three repetitions or any descent fails. |
| P127 `intersection` | Two two-element integer lists with ordered endpoints; negative endpoints, disjoint/touching intervals, containment, and symmetry. Length is `min(end)-max(start)`, **not** an inclusive point count. Return uppercase `"YES"` iff this length is prime, otherwise `"NO"`. Includes prime/composite/square/pseudoprime lengths through about `1.1e9`; square-root trial division is fast enough. |
| P128 `prod_signs` | Integer lists including zeros, all sign combinations, empty input, and large integers. Return sum of absolute values times the product of signs; any zero makes the result zero. Empty input returns exactly None. |
| P135 `can_arrange` | Lists of distinct integers, including negatives, empty/singleton, increasing, decreasing, and several separate descents. Return the largest zero-based `i >= 1` with `arr[i] < arr[i-1]`, else `-1`. No wraparound predecessor for index zero and no duplicate-value cases. |

## Validation

`test_verifier.py` contains independent correct submissions for all 20 tasks,
deliberately incorrect submissions for every task, and regression checks for
comparison rules, input mutation, source execution, aliases, exceptions,
recursion limits, deterministic/concurrent invocation, memory limits, process
cleanup, and startup/per-input timeouts. It also cross-checks the primality
oracle against trial division on small integers and checks numerical domains.

Run `python3 -m unittest -v test_verifier`. The available local interpreter is
Python 3.10.12, without NumPy. No packages were installed. The implementation
uses APIs available in the specified Python 3.12 environment; actual 3.12 and
NumPy execution cannot be validated here. A conditional NumPy scalar check is
included and skipped when NumPy is absent. Both grader and stub residual use
the executing interpreter's `sum` and `math.pow` semantics.

Completed local validation: 13 test methods passed, and one NumPy-dependent
method was skipped. The initial 11-method run took about 17 seconds (including
deliberate four-second timeouts); the three additional deadline, memory, and
descendant-cleanup checks passed in about 7 seconds. There are 4,097 fixed task
inputs across all 20 tasks.
