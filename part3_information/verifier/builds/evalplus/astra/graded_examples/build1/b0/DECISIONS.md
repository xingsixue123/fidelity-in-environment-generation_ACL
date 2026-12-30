# Grader decisions

The only specification sources are the supplied `README.md`, the twenty task
files, and their sixty graded example submissions. `verifier.py` is standalone;
it does not read the input directory at grading time. Its public interface is
`verify(task_id, code)`, returning exactly `"PASS"` or `"FAIL"`.

## Shared execution and comparison rules

- Source is used verbatim, without removing Markdown fences, stray `python`
  tokens, or supplying missing imports. It must load and define the named
  callable. Helpers, imports, module globals, and extra code are allowed. The
  program is loaded as a module named `__submission__`; its main guard does not
  run. A submission is loaded once, then called repeatedly with fresh input
  objects. No state is shared between separate `verify` calls.
- Every submission executes in a fresh `sys.executable` subprocess with `-I -B`.
  Submitted source is never executed in the grader process. Expected values are
  computed in the parent and are never sent to the child. Results cross the
  boundary as tagged JSON data, not pickle or executable representations.
- **Every task has the same limits:** eight seconds of wall time for child
  communication and execution, six seconds of CPU time (seven-second hard
  limit), 1 GiB address space, 16 MiB regular-file limit, and 64 open file
  descriptors. Core dumps are disabled. Numerical-library thread counts are
  limited to one. Normal successful calls take well under a second locally;
  setup and cleanup add a small amount to the wall limit. All tasks use moderate
  test sizes and do not demand a particular algorithm.
- Standard output and standard error, including ordinary writes to descriptors
  1 and 2, are discarded. Printing a verdict cannot substitute for a return
  value. The parent separately bounds response bytes to 16 MiB and kills the
  subprocess process group on completion or failure, including on timeouts.
- Syntax/load errors, missing functions, exceptions including `SystemExit` and
  `KeyboardInterrupt`, unsupported results, nonfinite numeric results, crashes,
  timeouts, and malformed protocol data yield `FAIL`. Invalid API arguments and
  internal grading errors also yield `FAIL`; exceptions are not exposed to the
  caller. Source is limited to 1,048,576 characters. Individual returned strings
  or sequences are limited to 250,000 elements, traversal to 250,000 nodes, and
  nesting to depth 16. These limits exceed all legitimate expected outputs in
  this suite.
- The subprocess and resource limits contain ordinary runaway model code; they
  are not a filesystem, network, or operating-system security sandbox against
  deliberately hostile programs. No network is needed or used by the grader.
- Returned list/tuple structure and order matter, including tuples inside the
  coordinate list. Strings compare exactly. Numeric answers use Python numeric
  value equality, so an exact integral float can equal an integer, and `0`/`1`
  can equal a Boolean. Built-in real numeric values and NumPy real/Boolean
  scalars are supported. Generators, sets, arrays in place of requested lists,
  and arbitrary objects with custom equality are not accepted.
- The only tolerant comparisons are P021 and P045, described below. Float
  tolerances do not apply to integer arithmetic tasks. Mutating argument lists
  is allowed because none of the statements requires preserving them; fresh
  arguments and independently computed expectations prevent contamination.
- Cases combine statement examples, all complete reported failing calls,
  exhaustive small domains, boundary cases, and deterministic generated cases.
  Each task has a private `random.Random` with seed `871903 + numeric_task_id`.
  No test is inferred from unavailable hidden tests. Finite testing cannot
  prove correctness on an unbounded domain; `PASS` means the implementation
  passed the documented suite.

## Per-task choices

### P001 — `separate_paren_groups` (288 calls)

Valid inputs are balanced parenthesis strings with optional ASCII spaces,
including the empty string and all-space strings. Malformed parentheses and
other characters are not tested. Remove spaces, split at every return to depth
zero, and return a list of the resulting strings in order. Spaces never create
empty groups. Comparisons are exact. Tests include all balanced strings through
five pairs, spaces between individual characters and groups, 200 nested pairs,
500 adjacent groups, and generated balanced strings. Uses the shared time limit.

### P003 — `below_zero` (1,327 calls)

Valid inputs are lists of integers, including empty lists, zero operations, and
large signed integers. Return whether **any** running balance is strictly below
zero. Reaching zero is allowed, and recovering later does not erase a previous
negative balance. Compare by exact Boolean value. Exhaustive lists of length
zero through four over `[-2,-1,0,1,2]`, generated walks adjusted to touch zero,
late overdrafts, and long/large-value walks distinguish prefix tests from final
sum tests. Uses the shared time limit.

### P021 — `rescale_to_unit` (450 calls)

Use lists of at least two finite real numbers with **distinct minimum and
maximum**. A constant list cannot simultaneously map its minimum to zero and
maximum to one, and the supplied passing program divides by the range, so
constant lists are excluded. Empty/singleton lists, NaN, infinities, and cases
whose range overflows are also excluded. Preserve order and duplicates; compare
a list of `(x-min)/(max-min)` values with `rel_tol=1e-9, abs_tol=1e-9`. Do not
require exact binary floating-point equality or intentional decimal rounding.
Cases cover descending/mixed-sign data, repeated endpoints, nonterminating
fractions, varied scales, and nearby distinct floats. Uses the shared time limit.

### P044 — `change_base` (769 calls)

Use nonnegative integers `x` and integer bases 2 through 9. Unary bases, zero,
negative bases, base 10, and negative `x` are outside the chosen domain, consistent
with the description and passing example. Return an exact string using digits
`0` through `base-1`, with no prefix or leading zeroes except that zero itself
is `"0"`. Cover every base, every `x` from 0 through 64, powers and neighboring
values, and larger integers up to 513 binary digits. Uses the shared time limit.

### P045 — `triangle_area` (536 calls)

Use finite nonnegative integer/float side lengths and heights; zero dimensions
are allowed as degenerate triangles. Negative dimensions and nonfinite numbers
are not tested. Return `a*h/2` as a real number, with `rel_tol=1e-9,
abs_tol=1e-12`. Tests include odd integer products, fractional dimensions such as
the reported `(10.5, 3.5)`, small/large scales, zero dimensions, and swapped
arguments. Rounding to cents or using integer division fails. Uses the shared
time limit.

### P049 — `modp` (1,250 calls)

Use integer `n >= 0` and integer `p >= 1`; `p` need not be prime. Negative
exponents and nonpositive moduli are not tested. Compare the numeric result
exactly to `pow(2, n, p)`. In particular, `(0,1)` yields zero, and modulus two is
valid. Small exponent/modulus combinations are exhaustive; other cases include
even and composite moduli, powers of two, moduli larger than `2**n`, large
integer moduli, and exponents up to 100,000. These sizes allow straightforward
iterative modular multiplication as well as exponentiation by squaring. Uses
the shared time limit.

### P051 — `remove_vowels` (302 calls)

Use arbitrary strings. Vowels mean the ten ASCII characters `aeiouAEIOU`; `y`
and `Y` stay, as established by the rejection of the implementation deleting
`y`. Preserve all remaining characters, order, case, punctuation, spaces,
control characters, and non-ASCII text. Compare strings exactly. Cover each
ASCII character, both vowel cases, repeated vowels, no-vowel text, multiline
text, representative Unicode, and generated strings. Uses the shared time limit.

### P068 — `pluck` (1,149 calls)

Use lists of nonnegative integers of length 0 through 10,000. Empty lists are
explicitly allowed by the prose and example despite the contradictory lower
bound in the constraints. There is no arbitrary upper bound on a node value.
Return `[]` if there is no even value; otherwise return the exact list
`[minimum_even_value, first_index]`. Zero is even. Exhaustive small lists,
duplicate minima, all-odd lists, values above 1,000, very large values, and
10,000-element arrays check ties, sentinel bugs, and indexing. Uses the shared
time limit.

### P079 — `decimal_to_binary` (618 calls)

Use nonnegative integers, including zero. Negative inputs are excluded because
the specified payload consists only of zeroes and ones, and the supplied
passing implementation does not produce a meaningful signed conversion.
Require exactly `"db" + unpadded_binary_digits + "db"`; zero is `"db0db"`.
Test small values, powers of two and both neighbors, asymmetric bit patterns,
generated large integers, and a 513-bit input. Uses the shared time limit.

### P087 — `get_row` (860 calls)

Use nested lists of integers, possibly ragged or empty, and an integer target.
Find every occurrence. Return a list of `(row, column)` tuples, ordered by row
ascending and then column descending **within that row**. Indices refer to the
original row, not its reversal. Require exact coordinates, tuple structure,
and ordering. Tests exhaust pairs of short binary rows, include missing targets
and empty rows, and generate varied ragged shapes and duplicate-heavy rows.
Uses the shared time limit.

### P091 — `is_bored` (280 calls)

The examples explicitly resolve an ambiguity against counting a lone `"I"`.
Follow the accepted implementation: split only on `.`, `?`, or `!`, strip each
piece, and count pieces beginning with the literal two characters `"I "`.
Consequently `"I"`, `"I."`, and `"I "` count zero after stripping; `"I am"`
counts one. `"I'm"`, `"Ice"`, lowercase `"i"`, and `I` followed directly by a
tab/newline do not qualify. Leading whitespace is ignored. Unfinished final
sentences can count. Compare integer counts exactly. Cases cover all three
delimiters, repeated punctuation, missing spaces after delimiters, word-prefix
traps, whitespace, and generated mixtures. Uses the shared time limit.

### P097 — `multiply` (1,886 calls)

Use any signed integers, including zero. The unit digit is the last decimal
digit of the magnitude: compare exactly to `(abs(a)%10)*(abs(b)%10)`. The result
does not inherit a sign. Exhaust all pairs from -20 through 20, reproduce the
signed examples, and add generated integers with up to 60 digits. Uses the
shared time limit.

### P108 — `count_nums` (2,160 calls)

Use integer lists, including empty lists and duplicates. Positive integers use
the ordinary digit sum; for a negative integer only its **most significant
digit** is negated. Count strictly positive sums. Zero and a sum of zero do not
qualify. Compare integer counts exactly. Test every integer from -1,000 through
1,000 individually, negative boundary patterns, duplicates, mixed arrays,
generated larger values, and powers of ten with up to 101 digits. This prevents
different errors from cancelling in an aggregate count. Uses the shared time
limit.

### P117 — `select_words` (657 calls)

Use ASCII letters and ASCII spaces only, with integer `n >= 0`. The truncated
failure report supports both repeated spaces and `n=0`: empty fields must not
appear among zero-consonant words. Its malformed/truncated call notation is not
treated as evidence that `s` can be a list. Words are nonempty space-delimited
runs, with leading/trailing/repeated spaces ignored. Vowels are case-insensitive
`aeiou`; `y` counts as a consonant, as in `Mary`. Return an exact list of original
words, preserving spelling, order, and duplicates. Cover every small consonant
count, uppercase vowels/consonants, zero-consonant words, repeated spaces, and
counts larger than any word. Uses the shared time limit.

### P122 — `add_elements` (1,533 calls)

Use nonempty integer lists of length at most 100 and `1 <= k <= len(arr)`.
Count digits in the magnitude, not the sign: include exactly `-99 <= x <= 99`
among the **first k positions**, then sum their signed values. Zero is included;
both -100 and 100 are excluded. Compare sums exactly. Tests cover every singleton
from -120 through 120, exhaustive short boundary lists and all their valid
prefix lengths, reported negative failures, large excluded values, and full
100-element lists. Uses the shared time limit.

### P129 — `minPath` (370 calls)

Use square grids of size at least two containing each integer `1..N*N` exactly
once, and positive integer `k`. Non-square grids, repeated/missing labels, and
`k=0` are excluded. Only orthogonal moves are allowed; revisiting is allowed;
the returned list contains exactly `k` visited values. Lexicographic minimization
starts at 1 and then alternates between 1 and its smallest orthogonal neighbor:
that neighbor always has 1 available as its own smallest next step. Compare
lists exactly, without minimizing sums or requiring distinct cells. Test all
2-by-2 permutations and lengths 1 through 9, every location of 1 in sizes 3–5,
larger shuffled grids, all edge/corner orientations, and paths up to length 257.
An independent dynamic-programming implementation validates the alternation
oracle in the regression tests. Uses the shared time limit.

### P140 — `fix_spaces` (1,788 calls)

Use arbitrary strings. A space is specifically ASCII ` `, not any whitespace.
Replace each maximal run of one or two spaces with the same number of
underscores; replace each maximal run of three or more spaces with one hyphen.
All other characters stay unchanged, including preexisting underscores/hyphens
and tabs/newlines. Compare strings exactly. Test runs at both ends and internally,
all short strings over space/text/punctuation/whitespace characters, mixed runs,
and a 10,000-space run. Uses the shared time limit.

### P142 — `sum_squares` (1,090 calls)

Use lists of signed integers, including empty lists. Indices are zero-based.
Multiples of three, including zero, are squared; remaining multiples of four
are cubed; all other entries contribute unchanged. Squaring takes precedence at
indices 0, 12, 24, etc. Compare sums exactly. Exhaust short lists, test isolated
nonzero values at each index through 40, include large integers and negative
cubes, and generate lists through length 100. Uses the shared time limit.

### P148 — `bf` (285 calls)

Use string arguments. Only the eight exact, case-sensitive planet names are
valid. Return a tuple of names strictly between the endpoints in order of
distance from the Sun, independent of argument order. Identical/adjacent planets
give `()`, as does either invalid name. The one-element result is a tuple such
as `('Venus',)`, following the prose despite the example's missing tuple comma.
Test every ordered valid pair, invalid names on either side, case changes,
extraneous whitespace, and identical invalid arguments. Uses the shared time
limit.

### P150 — `x_or_y` (784 calls)

Use integer `n`, including negatives and zero, and integer `x`/`y` values.
Primes are exactly integers at least two with no divisor from two through the
integer square root, inclusive. Return `x` for primes and `y` otherwise, by exact
numeric equality. Negative inputs are explicitly required by a supplied failure.
Tests cover every `n` from -30 through 500, prime squares, semiprimes, Carmichael
numbers, primes up to 1,000,003, and generated values. Returned alternatives
include zero, negatives, equal values, and large integers, avoiding truthiness
shortcuts. Uses the shared time limit.

## Validation

`python3 test_verifier.py` exercises all sixty supplied submissions, twenty
independently written correct implementations, twenty targeted incorrect
implementations, and a missing-result implementation for every task. Additional
checks cover malformed source/API calls, exceptions and process exits, return
types, nonfinite values, cyclic/oversized output, stdout/stderr noise, forged
protocol output, CPU and wall timeouts, recovery, and concurrent calls. A NumPy
scalar compatibility check runs when NumPy is installed; NumPy is not installed
in the local development interpreter, so that check is skipped here. No package
was downloaded or installed.

All sixty provided verdicts are reproduced. All executed regression checks pass,
including the independent dynamic-programming path implementation and timeout
recovery. The verifier needs only the standard library; NumPy remains available
to submitted programs when installed by the grading environment.
