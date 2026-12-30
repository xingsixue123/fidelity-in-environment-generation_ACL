# Hidden grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"` for the 20
requested task IDs. It is self-contained and uses only the standard library.
The supplied README, task statements, and task owner's answers are the only
sources for the specification. In particular, the owner's literal interpretations
take precedence over any different benchmark implementation.

## Fixed tests and comparison

There are **1,423 distinct inputs** across the 20 tasks. Each task uses explicit
examples and boundary cases, plus a fixed collection constructed with
`random.Random(0xC0DE + int(task_id[1:]))`. The generator is recreated with that
same seed on every call; there is no fresh fuzzing, adaptive testing, or retry
under another seed. Only the inputs returned by `_inputs(task_id)` are tested.
Duplicate inputs are removed without changing order.

Expected results are computed in the parent process by small independent
oracles. Submitted code never executes in that process. Each returned value is
encoded as tagged JSON, preserving integers, floats, booleans, strings, lists,
and tuples. Rational, decimal, and complex numeric values are also transported
without executable deserialization. Unsupported return objects fail; arbitrary
user-defined equality methods are not executed in the grader. In particular,
NumPy arrays are not converted into lists. The oracle code, other test inputs,
and expected answers are not sent to the submission process.

Except for P021 and P045, comparison is ordinary Python `actual == expected`
after decoding. Thus `1 == True`, `0 == False`, and `6.0 == 6` are accepted.
Large integers are preserved exactly, and an inexact large float does not equal
the correct integer. Lists and tuples remain different: P087 requires a list
whose coordinates compare equal to tuples, and P148 requires a tuple result.

P021 requires a list of the correct length and checks corresponding values with
**absolute error <= 1e-6**, preserving order. A tuple or NumPy array fails. P045
uses that same absolute tolerance for its scalar result. NaN and infinity fail.
No relative tolerance, rounding requirement, or exact 0.0/1.0 endpoint
requirement is imposed. All other tasks use exact equality without tolerance.

Input mutation is allowed: only the returned result matters. Inputs are decoded
afresh for each process, so mutation cannot alter another test or the oracle.

## Execution and limits

- The complete source is compiled and executed unchanged as a module named
  `submission`. Imports and helpers are allowed. All unguarded top-level code
  runs. A `if __name__ == '__main__':` demo does **not** run; this is the chosen
  resolution of the owner's open question about module versus script semantics.
- No typing import, other import, or definition is inserted into the submitted
  namespace. Unimported `List` annotations fail unless the submitted program
  itself postpones annotation evaluation. Markdown fences and surrounding prose
  are not extracted or repaired.
- Every input runs in a **fresh subprocess using `sys.executable`**, including
  a fresh execution of the whole submission. Globals and top-level side effects
  do not leak between inputs. The required function must exist and be callable.
- The wall-clock allowance is **4 seconds per input**, including interpreter
  startup, top-level execution, the function call, and result transport. All
  reference calculations take much less than one second, so the owner's
  `max(4 seconds, 4 * reference time)` rule reduces to four seconds throughout.
  The parent enforces the deadline; catching exceptions in the submission cannot
  disable it. Syntax errors, exceptions, crashes, early process exits, missing
  results, and deadlines yield `FAIL`.
- To honor per-input allowances while keeping verification near the README's
  30-second ceiling, the parent runs `ceil(number_of_inputs / 6)` processes at
  most concurrently: **9 to 18 processes** for the current suites. A work-conserving
  schedule of inputs each lasting at most four seconds needs less than about
  28 seconds, plus launch and cleanup overhead. There is no shorter cumulative
  CPU budget that rejects a solution merely for using its individual allowances.
  Normal solutions are much faster; the first failure stops the suite. This is
  an operational bound on a normally scheduled machine, not a real-time OS
  guarantee under arbitrary host overload.
- Each child has hard limits of **1 GiB address space**, **5 CPU seconds** as a
  fallback to the wall timer, **1 MiB per regular file**, **64 open descriptors**,
  and no core dumps. BLAS/OpenMP thread counts are set to one. Return transport
  is limited to 64 KiB, nesting depth 40, individual strings of 16,000 characters,
  and sequences of 2,000 items; all valid task outputs fit comfortably.
- Each input has its own temporary working directory. Standard output and error
  go to `/dev/null`, so printing neither changes a result nor blocks a pipe.
  Results use a separate inherited descriptor and safe JSON decoding. The
  environment is sanitized, user site packages are disabled, the temporary
  working directory is removed from the import path, and `PYTHONHASHSEED=0` is
  fixed. Ordinary installed packages, including NumPy when present, can be used.
- Each child gets a separate process group. The parent kills that group on
  completion or failure, then closes descriptors and removes temporary files.
  Invalid API arguments and internal execution/transport errors also return
  `FAIL`; `verify` catches exceptions rather than propagating them.

These are **best-effort process isolation and resource limits**, not a full OS
security sandbox. The child still has the launching user's OS permissions.
Deliberate same-user filesystem access, signals to unrelated processes,
introspection, forged result descriptors, or descendants escaping their process
group are not comprehensively contained. A stronger adversarial deployment
would need external OS isolation. No network service is used by the grader.

## Per-task domains and interpretation

The four-second per-input limit and comparison policy above apply to every row.
All values are ordinary Python inputs of the stated kind. Apart from the
explicit grid exceptions, tested lists have at most 70 elements; strings have
at most 650 characters. Integer magnitude can be much larger than list length.
Invalid input types are not function-level tests.

| Task / function | Inputs | Interpretation and coverage |
| --- | ---: | --- |
| P001 `separate_paren_groups` | 57 | Balanced parenthesis strings with optional U+0020 spaces; groups are separated when nesting returns to zero. Empty input returns `[]`. Nesting reaches depth 18, and adjacent groups and spaces inside groups are covered. No spaces-only string, malformed parentheses, tabs, or other characters are tested. Output is the ordered list of groups without spaces. |
| P003 `below_zero` | 74 | Integer operations, including an empty list, zero operations, and individual magnitudes through 1e9. A negative **prefix** balance suffices even if the final balance recovers. Touching zero does not suffice. Large accumulated balances, late overdrafts, and early withdrawals are covered. Output compares equal to the appropriate boolean. |
| P021 `rescale_to_unit` | 61 | Lists of 2–70 finite floats containing at least two distinct values. The result is `(x-min)/(max-min)` in original order. Negative values, duplicates, reversed endpoints, and very small ranges are covered. Constant lists, NaN, and infinity are excluded because the requested transform is undefined for them. List shape and per-element absolute tolerance apply. |
| P044 `change_base` | 91 | Nonnegative integers, bases 2 through 9 only; values reach approximately 1e12. Zero must be `'0'`. Powers of each base and their neighbors, single digits, and internal zeros are covered. Output is the ordinary base representation without leading zeros or prefixes. Negative integers and bases outside 2–9 are never tested. |
| P045 `triangle_area` | 52 | Positive finite integer or float base and height. Expected area is `a*h/2`, with absolute tolerance 1e-6. Fractional dimensions, unequal dimensions, odd products, very small areas, and larger areas are covered. Negative or zero dimensions are excluded as an unresolved degenerate-geometry case. |
| P049 `modp` | 90 | Integer `n >= 0`, integer `p >= 1`, both at most 1,048,576. Expected value is exact `pow(2,n,p)`. Even and composite moduli, powers of two, primes, `n=0`, and `p=1` are included. In particular, `modp(0,1) == 0`. Linear loops and direct `2**n % p` are allowed; fast modular exponentiation is not required. |
| P051 `remove_vowels` | 59 | ASCII text, including tabs, newlines, carriage returns, punctuation, digits, and empty strings. Remove exactly ASCII `aeiouAEIOU`. Keep `y` and `Y`, original consonant case, every whitespace character, and all other characters. No non-breaking spaces or non-ASCII letters are tested. |
| P068 `pluck` | 62 | Lists of nonnegative integers, including the explicitly documented empty case. Return `[smallest_even_value, first_index]`, with zero treated as even; return `[]` if no even value exists. Tied minima, later minima, and a minimum at the final index are covered. |
| P079 `decimal_to_binary` | 72 | Nonnegative integers through 1e31. Return `'db' + binary_digits + 'db'` with no `0b` prefix or leading zeros. Zero must be `'db0db'`. Powers of two and their neighbors, including values beyond float integer precision, are covered. Negative inputs are excluded. |
| P087 `get_row` | 56 | Ragged integer grids, at most 8 rows and 14 columns per row, with empty grids/rows and negative values allowed. Return a list of `(row,column)` tuples, ordered by ascending row and descending column within a row. Include every occurrence; missing targets give `[]`. Lists substituted for coordinate tuples fail. |
| P091 `is_bored` | 64 | Plain ASCII text without tabs/newlines. Split on each `.`, `?`, or `!`, strip surrounding whitespace from each fragment, then count only fragments beginning with capital `'I '`. Leading spaces at the start and no space after a delimiter are allowed. A bare `'I'` or lowercase `'i '` does not count. Repeated delimiters and trailing fragments are covered. Sentences starting with `I,` or `I'm` are never tested. |
| P097 `multiply` | 99 | Signed integers with magnitudes up to 1e10. Take the final decimal digit **ignoring the sign**, then multiply the two digits. Negative values in either or both positions are heavily represented; `multiply(-13,4) == 12`. Python's negative `% 10` interpretation fails. Zero and trailing zero digits are included. |
| P108 `count_nums` | 54 | Integer lists, including empty lists, zero, duplicates, and magnitudes through approximately 1e85. For negative numbers negate **only the first decimal digit**; all later digits remain positive. Count strictly positive digit sums; zero sums do not count. Single negative digits and negative values just below, at, and above the zero-sum boundary are covered. |
| P117 `select_words` | 65 | ASCII letters and U+0020 spaces only; empty and spaces-only strings, repeated spaces, and `n=0` are included. Words are nonempty whitespace-separated tokens. ASCII vowels are not consonants, case is ignored for counting, and `y/Y` are consonants. Preserve the spelling, order, and multiplicity of matching words. |
| P122 `add_elements` | 64 | Nonempty integer lists and `1 <= k <= len(arr)`. Sum exactly those first-`k` elements satisfying `abs(value) <= 99`. The sign is not a digit: values -10 through -99 are included in many tests. Zero, +/-99, +/-100, and prefix boundaries are covered. No empty arrays or invalid `k` are tested. |
| P129 `minPath` | 77 | Square permutation grids of 1 through `N*N`, with `2 <= N <= 5` and `1 <= k <= 25`. Start anywhere, move only along shared edges, and visit exactly `k` cells; revisits are allowed. Minimize lexicographically, not by sum. All 2x2 permutations and every position of 1 for each larger size are covered, including grids where 2 is not adjacent to 1. The oracle uses dynamic programming over all starts. Greedy solutions pass; exhaustive enumeration of all paths is too slow on the largest cases. |
| P140 `fix_spaces` | 79 | Strings containing ordinary text, underscores/dashes, tabs, newlines, and Chinese characters. A maximal run of one or two U+0020 spaces becomes respectively `_` or `__`; a run of three or more becomes a single `-`. Other characters stay unchanged. Leading/trailing runs and all-space strings are covered. No non-breaking spaces occur. |
| P142 `sum_squares` | 58 | Integer lists, including empty lists, zero, negative values, and magnitudes up to 3e9. Use zero-based indices: square multiples of 3, otherwise cube multiples of 4, otherwise leave unchanged. Index 0 and common multiples such as 12 are squared. Sum using exact equality with the integer result. Equal floats are accepted, but precision-losing float arithmetic fails the large-value tests. |
| P148 `bf` | 82 | All 64 ordered pairs of correctly capitalized planet names, including equal names, plus invalid names such as `Pluto`, empty strings, and misspellings. Return a tuple of planets strictly between the endpoints, always ordered outward from the Sun. Invalid endpoints, equal endpoints, or adjacent endpoints give `()`. Reversed arguments are included. Lowercase and space-padded names are never tested. |
| P150 `x_or_y` | 107 | Integer `n` from -101 through 7921, with distinct integer `x`/`y` values and zero-valued choices included. Return `x` exactly when `n` is prime; return `y` for every `n <= 1`, including all tested nonpositive values. Include prime squares, other composites, primes, and values near the upper bound. Linear trial division is permitted. |

## Validation

`test_verifier.py` contains independent correct implementations for all 20 tasks,
42 deliberate incorrect implementations, and execution-policy regressions.
Every expected answer was cross-checked against those independent implementations.
The P129 dynamic-programming oracle was additionally checked by exhaustive path
enumeration on all 24 permutations of a 2x2 grid for lengths 1 through 6.

The local validation passed **96 end-to-end verifier checks**. These cover all correct
implementations and all mutants, integer/boolean equality, float tolerance,
input mutation, linear/direct modular exponentiation, imported and postponed
typing annotations, module guards, top-level exceptions, stdout/stderr noise,
fenced/prose source, missing functions, early exits, hangs, cyclic/oversized
results, state isolation, sleeping but timely functions, exponential path
enumeration, and invalid API inputs. A correct submission sleeping 3.5 seconds
per input also passes, exercising nearly full individual allowances in parallel.
Infinite loops and overlong sleeps failed in approximately four seconds.

The available local interpreter is **Python 3.10.12**. No packages were installed,
and NumPy is unavailable locally, so the four optional NumPy integration checks
were skipped. The implementation uses APIs supported by the specified Linux /
Python 3.12 target, but execution on Python 3.12 itself and those optional NumPy
checks were not verified in this workspace. Run `python3 test_verifier.py` to
repeat the validation; NumPy checks run automatically when NumPy is available.
