# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. It reads the
committed `cases.json` relative to its own file, independent of the caller's
working directory. There are **3,705 fixed cases across 20 tasks**. Verification
does not generate inputs, regenerate answers, use external services, or install
anything. `build_cases.py` records how these cases and answers were constructed
from the supplied statements and owner answers; its seeded construction is a
development tool, not part of verification.

## Submission execution and comparison

- The complete, unmodified source is compiled and executed in a new subprocess
  using `sys.executable`. No imports, definitions, fence extraction, or prose
  removal are added to the submitted source. Missing `List` imports fail unless
  the submission itself postpones annotation evaluation. Syntax errors, missing
  or noncallable entry points, exceptions (including `SystemExit`), crashes,
  oversized results and timeouts fail. Unknown task IDs and invalid API arguments
  also return `FAIL`. The public API catches exceptions rather than raising them.
- The submission is an imported-style module named `submission`, registered in
  `sys.modules`. All ordinary top-level code runs; a guarded
  `if __name__ == '__main__':` demo does not. This permits ordinary imports,
  classes and decorators without treating demonstration code as part of the
  requested function. A separate process is created for each verification, with
  all that verification's function calls in the same process and fixed order.
  Module state persists between those calls. Every input is freshly decoded,
  so mutating arguments is allowed and cannot corrupt subsequent test data.
- Each input has a **4-second wall-clock limit**, including result serialization.
  Startup (imports and top-level execution) and shutdown each also have a
  4-second limit. These small-input reference computations take milliseconds,
  so the owner's `max(4 seconds, 4 × reference time)` rule reduces to 4 seconds.
  The grader stops at the first failure and kills the subprocess group.
  Ordinary correct programs finish in a fraction of a second to a few seconds;
  an initial hang fails in about four seconds. O(n) modular exponent loops,
  direct `2**n % p`, O(n) trial division and other algorithms that meet each
  input's limit are accepted.
- **Timing conflict resolved in favor of the explicit owner answer:** there is
  no cumulative 30-second deadline. Such a deadline would contradict the owner's
  requirement that a slow correct program passes whenever each input finishes
  within its own limit. Therefore a program that deliberately spends several
  seconds on every correct answer can take longer than the README's approximate
  30-second expectation. Input deadlines do not accumulate or shorten later
  inputs' allowances.
- Ordinary results are compared with Python `==`, preserving lists versus
  tuples and exact integer arithmetic. Thus `1 == True`, `0 == False`, and
  `6.0 == 6` are accepted. Integers are never converted to floating point for
  comparison. For P021 and P045 only, each numeric result is accepted when its
  absolute error is at most `1e-6`, with no relative tolerance. P021 requires a
  list of matching length and compares elements in order. Tuples and numpy
  arrays fail P021. Nonfinite floating outputs fail these tolerance checks.
- A bounded, tagged JSON protocol retains list/tuple distinctions. It supports
  ordinary scalar numbers (including exact Fraction/Decimal values and numpy
  scalars), strings and nested lists/tuples. Unsupported objects, arrays,
  generators and cyclic structures fail; custom equality methods are not run
  in the parent. There is no pickle/deserialization execution. Expected answers
  stay in the parent, and only the current input is sent to the child.

## Resource and isolation choices

The worker uses an isolated Python invocation, a temporary working directory,
empty standard input, and discarded stdout/stderr. Printing does not affect a
verdict or fill an output buffer. A separate pipe carries results. Source size
and each serialized result are limited to 1 MiB. Linux limits restrict virtual
address space to 1 GiB, ordinary file size to 1 MiB and open descriptors to 64;
core dumps are disabled. Numerical-library thread counts are set to one. There
is no cumulative CPU quota that would override the per-input timing rule.
Temporary files and the worker's process group are cleaned up after each run.

This is best-effort isolation for erroneous model-written programs, **not an OS
security sandbox**. It does not prevent deliberate absolute-path filesystem
access, network access, parent signaling, protocol forgery, or descendants that
escape the process group. Python introspection is not treated as a security
boundary. A deployment grading deliberately hostile programs needs an external
container/user/filesystem/network sandbox. The worker does not inherit the
parent's full environment or import path and cannot accidentally import grader
helpers from its temporary working directory.

There are no fresh random tests, retries, seed sweeps or additional hidden input
sources. One subprocess is used per verification; no particular interpreter
hash seed is required. A finite suite supplies evidence of correctness rather
than a mathematical proof for all possible implementations.

## Decisions by task

| Task | Cases | Tested domain and required behavior |
| --- | ---: | --- |
| P001 `separate_paren_groups` | 73 | Balanced parentheses, with only ASCII spaces ignored; strings up to 650 characters and nesting through depth 18. Return complete top-level groups in order with spaces removed. Empty string returns `[]`. Spaces-only strings, malformed parentheses, tabs and other symbols are excluded. |
| P003 `below_zero` | 486 | Integer operation lists of length 0–70, magnitudes up to `10**9`. Return whether **any prefix**, starting from zero, has negative balance. Zero is not negative; empty input is false. Exhaustive short sequences plus large-value sequences cover dips followed by recovery. |
| P021 `rescale_to_unit` | 92 | Finite numbers, 2–70 elements, with distinct minimum and maximum. Preserve order and duplicates; expected values are `(x-min)/(max-min)`. Include negative inputs, tiny spans and large offsets. Constant lists are excluded because the stated simultaneous 0/1 mapping is impossible. Output must be a list; absolute per-element tolerance is `1e-6`, including endpoints. |
| P044 `change_base` | 223 | Nonnegative integers below `10**12`, bases 2–9. Return the usual digit string, without prefix or leading zeros. Zero **must** be `'0'`. Each base has digit boundaries and powers with neighboring values. Negative values and other bases are excluded. |
| P045 `triangle_area` | 71 | Finite nonnegative lengths/heights, including zero, fractional values and small magnitudes; dimensions at most 10,000. Expected area is `a*h/2`, absolute tolerance `1e-6`. Degenerate zero dimensions give zero. Negative dimensions are excluded. |
| P049 `modp` | 146 | `0 <= n <= 1,048,576`, `1 <= p <= 1,048,576`; exact `2**n mod p`. Include even/composite moduli, powers of two and large exponents. In particular, `modp(0,1) == 0`, as does every case with `p=1`. No negative exponents or nonpositive moduli. Fast exponentiation is not required. |
| P051 `remove_vowels` | 84 | ASCII text up to 650 characters, including digits, punctuation, spaces, tabs, LF and CR. Remove only `aeiouAEIOU`; preserve `y/Y`, case, order and every other character, including leading/trailing whitespace. Empty input returns `''`. No nonbreaking spaces. |
| P068 `pluck` | 101 | Nonnegative integer lists of length 0–70. Return `[smallest_even_value, first_index]`, including zero as even. Empty or all-odd inputs return `[]`. The statement's empty examples override its inconsistent minimum-length constraint. Negative nodes are excluded. |
| P079 `decimal_to_binary` | 113 | Nonnegative integers through approximately `10**31`. Return exactly `'db' + binary_digits + 'db'`, including `'db0db'` for zero; no `0b`, sign or leading zeros. Powers of two and adjacent values expose floating-point conversion errors. Negative inputs are excluded. |
| P087 `get_row` | 96 | Ragged integer grids, 0–8 rows and 0–14 columns per row, including empty rows, absent targets, negatives and duplicates. Return a **list of tuples**, ordered by ascending row and descending column within each row, with zero-based indices. A coordinate represented by a list fails. |
| P091 `is_bored` | 121 | Plain ASCII sentences split at each `.`, `?` or `!`; strip each fragment and count only those starting with capital `'I '` (I plus ASCII space). Count initial leading-space cases and sentences with no space after the delimiter. Standalone `'I'`, lowercase `'i '`, internal I and words such as `It` do not count. Empty fragments are ignored. Starts with `I,` or `I'm`, tabs and newlines are excluded. |
| P097 `multiply` | 469 | Signed integers with absolute values through `10**10`. Multiply the two decimal last digits ignoring signs: `abs(a)%10 * (abs(b)%10)`. All signed one-digit pairs and many larger signed pairs are included. `multiply(-13,4)` must be 12. |
| P108 `count_nums` | 269 | Integer lists of length 0–70, magnitudes through `10**85`. For a negative value only the most significant digit contributes negatively; other digits contribute positively. Count strictly positive sums, excluding zero sums. Include single negative digits, powers of ten, cancellation boundaries and very large integers. Empty input returns zero. |
| P117 `select_words` | 100 | ASCII letters and ASCII spaces only; repeated, leading and trailing spaces are allowed. Split into nonempty words, preserve original spelling/order/duplicates and count consonants case-insensitively using ASCII vowels. `y/Y` are consonants. Include `n=0`, which selects vowel-only words, and n larger than any word length. Empty and spaces-only strings return `[]`. |
| P122 `add_elements` | 308 | Nonempty integer lists of length 1–70, `1 <= k <= len(arr)`. Sum only the first k elements whose absolute value is below 100. The minus sign is not a digit: all values -99 through -10 qualify. Tests sweep the boundaries -100/-99 and 99/100 and distinguish slicing by k from filtering the entire list. |
| P129 `minPath` | 272 | Square permutation grids, N=2–5, and k=1–25. Path length counts visited cells; orthogonal moves only; revisits allowed. Return the lexicographically smallest value list. Includes every 2×2 permutation and places 1 at every position in each larger grid size. Answers are generated by dynamic programming over all possible starting cells; a greedy solution also passes. Exponential enumeration fails on long paths. |
| P140 `fix_spaces` | 103 | Strings up to 650 characters. Each **maximal** run of one or two U+0020 spaces becomes one or two underscores respectively; a run of at least three becomes one hyphen. Leading/trailing runs count. Tabs, LF, Chinese characters, existing underscores/hyphens and all other characters stay unchanged. Include empty and spaces-only strings. No nonbreaking spaces. |
| P142 `sum_squares` | 147 | Integer lists of length 0–70 with absolute values through `3*10**9`. At zero-based indices divisible by 3, square; otherwise at indices divisible by 4, cube; otherwise preserve. Squaring takes precedence at 0,12,24,…; return the exact total. Empty input gives zero. Exactly equal floats pass, but large odd cubes catch precision loss from float arithmetic. |
| P148 `bf` | 120 | Every pair of canonical planet names, in both orders and including identical names, plus invalid names such as `Pluto`, `''` and misspellings. Return a **tuple** of strictly intervening planets in solar order; adjacent/equal names and invalid endpoints give `()`. The one-planet example's missing comma is a documentation typo: the answer is a one-element tuple. Lowercase and padded names are not tested. |
| P150 `x_or_y` | 311 | Integer n from -101 through 7921; integer x/y can be positive, negative, zero, large or equal. Return x exactly when n is prime, else y. Every n <= 0 and n=1 is nonprime. Include 2, primes, odd composites, prime squares and Carmichael numbers. O(n) trial division is acceptable on these sizes. |

## Validation

Run `python3 test_verifier.py`. The checks include independently written correct
programs for all tasks, constant wrong outputs for all tasks, 35 targeted semantic
mutants, equality/container/tolerance behavior, input mutation, module execution,
missing typing imports, malformed source, crashes, memory/output limits, repeated
verification and real timeouts. They also verify all committed case domains and
reproducibility, and cross-check the path oracle by exhaustive enumeration on
small grids. A correct program taking over four seconds across its inputs checks
that deadlines reset per input. Separate tests accept linear modular arithmetic
and direct exponentiation.

The available local interpreter is **Python 3.10.12**; the implementation uses
standard-library facilities available in the specified Python 3.12 environment.
Numpy is not installed locally, so the optional numpy integration test is skipped;
no package was installed. Array results have no accepted protocol encoding, and
numpy integration checks are included for an environment where it is available.

The completed local run reported **12 test groups: 11 passed, 1 skipped**, in
18.5 seconds. All 20 correct-program verifications individually took under
0.03 seconds in a separate timing check. An additional exhaustive-path submission
was checked against P129's per-input deadline.
