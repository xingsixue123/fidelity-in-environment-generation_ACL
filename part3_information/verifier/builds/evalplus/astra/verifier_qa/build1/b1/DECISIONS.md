# Grading decisions

The task statements in the supplied read-only `spec_1/tasks/` directory and the
owner's 32 answers are the only task sources. The owner's answers take precedence
over ambiguous wording and README defaults. No network access, downloads, or
package installation were used.

## Interface and execution

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"` for all 20 task
IDs. Unknown IDs, non-string arguments, syntax errors, missing callables, exceptions,
timeouts, and worker failures return `"FAIL"`. The API catches failures and does not
execute submission code in its own process. It needs no external data files or
third-party packages.

Each submission gets one fresh subprocess launched with `sys.executable`, a fresh
working directory beside the verifier, and fresh module globals. The complete
source is compiled without inherited future flags and executed verbatim. There is
no fence/prose extraction, dedenting, body completion, injected import, injected
helper, or preloaded annotation name. A submission's own future imports work
normally. Its final binding to the required name must be callable; aliases such as
`strlen = len` work. The same callable and globals are reused across its test inputs.

**Main guard decision (owner answer 6):** the module name is `__submission__`, and
it is registered in `sys.modules`. Code guarded by `if __name__ == '__main__':`
does not execute. These are function tasks; optional command-line demos should not
interfere with the function. Unguarded top-level code executes normally. Stdin is
empty, so an unhandled `input()` raises and fails. Stdout/stderr go to the null
device: printing is allowed and cannot be mistaken for a verdict or exhaust an
output buffer. Top-level exit and exit during a call fail, even with status zero.

**Timing (owner answer 8):** startup/import/module execution has a four-second
wall-clock limit. Each individual test gets a separate fresh four-second limit,
including argument delivery, the call, and comparison. The parent enforces the
deadline, so catching exceptions or hanging in output comparison does not evade it.
There are no retries and **no separate whole-submission deadline**. This explicitly
follows the owner's answer rather than imposing the README's approximate 30-second
ceiling. Normal submissions finish in much less than 30 seconds; a submission
taking nearly four seconds on every input can exceed it. All fixture computations
are fast, so the owner's `max(4 s, 4 × reference time)` rule reduces to four seconds.
There is no aggregate CPU limit or lowered recursion limit; `RecursionError` fails.

**Isolation decision (owner answers 7 and 25):** protection covers accidental
misbehaviour, including loops, excessive output, crashes, and ordinary child
processes. The worker has a 2 GiB virtual-memory limit, a 1 MiB per-file write limit,
and disabled core dumps. Numerical-library thread counts are set to one. Existing
stricter hard resource limits remain stricter. No per-user process-count limit is
set, because that can affect unrelated jobs. The process group is killed on every
exit path, including success, and temporary files are removed.

This is **not a security sandbox against deliberate filesystem, network, process,
or interpreter tampering**. It inherits the host user's permissions; the grading
environment is specified to have no network. Hostile code would need OS/container
isolation outside this API. Control traffic uses dedicated pipes, separate from
candidate stdin/stdout. Only trusted parent-generated requests are unpickled in
the worker; the parent reads fixed status bytes and never unpickles a returned
object. The oracle is copied separately from mutable candidate arguments.

**Reproducibility decision (owner answer 26):** fixture generation has a fixed,
task-specific seed and does not consume the caller's global RNG state. Python's
worker RNG and hash seed are fixed. Every fixture runs once, with no stochastic
reruns. Repeated inputs in some suites deliberately exercise persistent function
state. A submission that reseeds itself, uses external state, or reads the clock
can still be nondeterministic; a finite grader cannot guarantee its future output.

## Output comparison and fixtures

Scalar comparison uses `bool(actual == expected)` without requiring scalar types
to match. Thus an equal float, Boolean/integer, or NumPy scalar is accepted.
Expected lists and tuples require the exact built-in container type, correct
length/order, and recursively matching elements; subclasses, generators, and
NumPy arrays do not substitute for lists. Expected `None` requires `actual is None`.

`truncate_number` instead requires `abs(actual - expected) <= 1e-6`.
`find_zero` has the separate finite-real residual rule below. A comparison that
raises or times out fails. Input mutation is allowed: every call gets a detached
copy and expected outputs remain independent.

There are 3,240 fixtures: hand-picked boundaries and deterministic generated
cases. Lists generally contain at most 40 items and strings at most 300 characters.
Tests stay within the owner's stated domains; excluded input formats and invalid
domains are not used to reject submissions. Coverage is finite, not a proof that
every possible implementation is correct on every possible input.

| Task | Fixtures | Inputs, expected behavior, and boundaries |
| --- | ---: | --- |
| P000 `has_close_elements` | 110 | Finite float lists, including empty/singleton, and positive thresholds. Check distinct positions with ordinary `abs(a-b) < threshold`, strictly. Include duplicates, negative values, exact boundaries, adjacent floats, the owner's rounding examples, and decimal-looking pairs whose float difference is just below the threshold. No non-positive thresholds or non-finite floats. |
| P002 `truncate_number` | 110 | Positive finite floats through about `2.9e9`; expected `number - int(number)` with absolute tolerance `1e-6`. Include `1.0`, `1000000000.0`, values just beside integers, and exponent-notation tiny values through `1e-323`. Do not specially test `3.0`, negative inputs, or NaN/infinity. |
| P006 `parse_nested_parens` | 97 | Empty string returns exact list `[]`. Otherwise use balanced, nonempty groups separated by single spaces, and return each group's maximum nesting depth. Include concatenated pairs, mixed groups, and depth 140. No leading/trailing/repeated spaces or unbalanced groups. |
| P009 `rolling_max` | 99 | Integer lists, including empty, all-negative, repeated, rising, and falling sequences. Return an exact list of prefix maxima. Mutation is permitted. |
| P022 `filter_integers` | 87 | Preserve order and duplicates of elements whose type is exactly built-in `int`. Explicitly drop Booleans, integer-valued floats, complex values, strings, bytes, `None`, dictionaries, tuples, sets, and nested lists; do not recurse into containers. No NumPy integers are supplied as inputs. Return an exact list. |
| P023 `strlen` | 91 | Python `len` in Unicode code points. Include empty strings, accented text, combining marks, astral characters, whitespace, newlines, and embedded NUL. UTF-8 byte counts, grapheme counts, and stripping are incorrect. |
| P032 `find_zero` | 106 | Integer coefficient lists of even length 2–20, ascending powers, magnitude at most `1.9e9`, with guaranteed real roots. Any finite real root is accepted when the residual is at most `1e-4`; see details below. Include multiple roots, repeated roots, trailing zero coefficients, large coefficients, and both all-zero lists specified by the owner. |
| P039 `prime_fib` | 12 | Every integer `n` from 1 through 12, using one-based indexing of prime Fibonacci values. The 12th value is `99194853094755497`. Oracles enumerate Fibonacci values and use deterministic Miller–Rabin valid over these 64-bit values. No zero/negative `n`. Large cases intentionally reject sufficiently slow primality checks. |
| P052 `below_threshold` | 110 | Integer lists and integer thresholds, including negatives and zero. Every element must be strictly below `t`; equality fails. Empty lists return true for thresholds 5, 0, and -1. |
| P063 `fibfib` | 106 | Every integer `n` from 0 through 102, plus selected repeated calls. Initial values 0, 0, 1; subsequent values sum the preceding three. Oracle uses exact integer recurrence. Memoized recursion is valid; plain exponential recursion times out on the large case. |
| P076 `is_simple_power` | 730 | Integer `x,n`, including zero, negative bases/targets, bases ±1, and magnitudes through `2**72` (about `4.7e21`). Ask whether `x == n**k` for some integer `k >= 0`. `x == 1` always succeeds, including base zero. Zero is a power only of zero. Cover odd/even negative-base powers, exact large powers and neighbors, and `(125,5)`. Oracle uses exact integer multiplication. |
| P099 `closest_integer` | 134 | Convert the input string with `float()` first, then round nearest with halfway cases away from zero. Include negative zero, leading/trailing zeros, `.5`, `-.27859`, `11.`, long digit strings, and a few values beyond `2**53`. In particular `'39456789009000000001'` gives `39456789008999997440`. No plus sign, exponent notation, surrounding whitespace, or non-finite values. Exact decimal rounding is deliberately not the oracle. |
| P102 `choose_num` | 378 | Positive integer endpoints up to 1,000,001, with widths up to 12,000, equal endpoints, parity boundaries, and reversed ranges. Return the largest even integer in inclusive `[x,y]`, or -1. No floats or non-positive inputs. |
| P112 `reverse_delete` | 104 | Two strings, including empty strings, repeated deletion characters, case distinctions, whitespace, and Unicode. Delete every character of `s` that occurs anywhere in `c`, preserving remaining order. Return the exact tuple `(remaining, remaining == remaining[::-1])`. Empty/single-character results are palindromes. |
| P123 `get_odd_collatz` | 167 | Positive integers through `10**34`. Include 1, powers of two, ordinary long trajectories, and values beyond exact float-integer range. Follow exact integer `n//2` or `3*n+1`, stop at 1, retain odd terms including 1, and return an exact ascending list. Fixtures are checked to terminate in at most 961 transitions; the actual maximum is 932. Default-depth recursive implementations fit. |
| P124 `valid_date` | 197 | String inputs with strict length 10, hyphens at positions 3 and 6, and digit widths 2/2/4. All fixtures use ASCII dates or ASCII malformed strings. Check month 1–12 and day 1 through 31/30/29 by month. February 29 is valid every year; year value is unchecked, including 0000. Reject short/long fields, whitespace including trailing newlines, alternative separators, signs, and nondigits. No non-string inputs or unstated Unicode-digit requirements. |
| P126 `is_sorted` | 123 | Lists of nonnegative integers, including empty and singleton lists. Require nondecreasing order and at most two occurrences of each value. The examples resolve “more than 1 duplicate”: two copies are allowed, three are not. Empty list returns true. |
| P127 `intersection` | 268 | Ordered closed intervals passed as two-element **lists**, with negative endpoints, degenerate/disjoint intervals, containment, and both argument orders. Intersection length is `min(ends) - max(starts)`, without adding one. Return exact uppercase scalar string `"YES"` iff this difference is prime; lengths below 2 give `"NO"`. Cover large primes and composites, prime squares, and lengths up to `1.1e9`. Square-root trial division fits the limit; value-linear primality scans do not. |
| P128 `prod_signs` | 102 | Signed integer lists, including zero, cancellations, repeated values, and empty input. Empty gives exactly `None`; otherwise return sum of absolute values times the product of signs. Any zero makes the result zero. |
| P135 `can_arrange` | 109 | Lists of distinct integers, including negatives, empty/singleton lists, and multiple descents. Return the largest zero-based index `i >= 1` with `arr[i] < arr[i-1]`; return -1 if none. No duplicate-valued inputs. |

## Polynomial comparison details

For nonzero polynomials the evaluator is exactly the stub's computation:

```python
sum([coeff * math.pow(x, i) for i, coeff in enumerate(xs)])
```

It uses the original coefficients, even if the candidate mutates its list. It does
not use Horner evaluation, stored-root equality, rounding to two decimals, or root
distance. A finite real result is required: strings, complex numbers (even with
zero imaginary part), NaN, and infinity fail. Standard real numbers and finite
`Decimal` values can be checked; `math.pow` supplies the stub's float conversion.
An overflow or other evaluation exception on a nonzero polynomial fails.

The two all-zero polynomials accept **any finite real number** directly, as the
owner specified. This avoids overflowing unused powers for huge but finite
returned values. For other polynomials, the tolerance is inclusive `<= 1e-4`.
Trailing zero coefficients are permitted, including effective even degrees and
repeated roots. Every selected polynomial has a real root with an achievable
residual. The exact example `[-6, 11, -6, 1]` is not a grading fixture, as requested;
the self-tests use it only to check that the comparator accepts all three roots.

82 of the 106 fixtures have a coefficient above 1000 in magnitude. Products with
three distinct real linear factors provide 36 multiple-root fixtures, alongside
other explicit examples. Other constructions cover irrational roots and high
degrees. The fixture constructors bound coefficient magnitudes and list lengths.

## Validation

`test_verifier.py` is an executable standard-library unittest suite. Run:

```sh
python3 -m unittest -v test_verifier
```

It exercises good programs for every task, including input-mutating rolling maxima,
memoized FibFib recursion, recursive Collatz, square-root intersection primality,
and a derivative-based polynomial root isolator. It also rejects deliberate
boundary/semantic errors for every task, invalid container types, missing imports
and helpers, fences/prose, absent callables, exits, exceptions, stdin reads, and
non-finite roots. Separate tests exercise module/call/comparison hangs, slow
algorithms, output noise, scalar equality, tolerance, final name binding, main
guards, mutation-safe residuals, reproducibility, and process/directory isolation.

Local validation uses the available **Python 3.10.12**. Python 3.12 and NumPy are not
installed in this workspace; nothing was installed. The verifier uses APIs
available in both Python 3.10 and 3.12 and launches the interpreter importing it,
so deployment under Python 3.12 uses that interpreter's native semantics. The
NumPy scalar/container regression test is automatically skipped locally and runs
when NumPy is available. No NumPy dependency is needed to grade other submissions.

Final local result: all eight available test groups passed in 29.863 seconds;
the ninth group (NumPy) was skipped because the package is unavailable. The full
3,240-fixture set accepted the corresponding good implementation for every task.
