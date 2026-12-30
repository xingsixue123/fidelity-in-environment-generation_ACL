# Grading decisions

The only task source is the supplied `spec_0/README.md` and its twenty task
statements. `verifier.py` is self-contained and exposes
`verify(task_id, code) -> "PASS" | "FAIL"`. No installed data, network access, or
third-party package is needed by the grader itself. `test_verifier.py` is the
development regression suite and is not needed at grading time.

## Common execution and comparison rules

- Each call uses a fresh `sys.executable -I -B` subprocess. The full program is
  compiled and executed there as module `__submission__`, with ordinary Python
  builtins and imports. The named callable is then called positionally. A
  `__name__ == "__main__"` block does not run. No missing imports or definitions
  are supplied on behalf of a submission. Helpers, classes, decorators, and
  top-level code are allowed.
- Cases for one submission share that module, as normal repeated function calls
  would. Every case gets independently deserialized arguments; input mutation is
  allowed and does not affect later cases. A few repeated cases check that the
  function still works after unrelated calls.
- Standard output and standard error are discarded, including top-level output.
  Results travel through a separate inherited file descriptor using JSON with
  explicit type tags. No pickle or submitted code executes in the grader process.
  Expected answers stay in the grader process.
- **All tasks have the same limits:** 10 seconds of subprocess wall time, 8
  seconds of CPU time, 1 GiB of virtual address space, and 8 MiB of result/file
  output. Individual returned strings are limited to 1,000,000 characters;
  sequences to 100,000 elements, 200,000 total nodes per result, and nesting depth
  16. These are well above the expected outputs. NumPy/BLAS thread counts are
  limited to one. A timeout kills the process group; ordinary descendants are
  also killed when the main process exits. Normal solutions finish well within
  the limits, and one timed-out call stays below the approximately 30-second
  requirement.
- Scratch directories are created next to `verifier.py` and removed afterward;
  that directory must be writable. This is subprocess and resource isolation,
  not a filesystem or operating-system security sandbox.
- Missing functions, invalid source, runtime exceptions (including `SystemExit`),
  early process exits, malformed/oversized results, nonfinite numeric results,
  and unsupported return types produce `FAIL`. Invalid API arguments and internal
  grading errors are caught and also produce `FAIL`.
- Strings match exactly. Required lists and tuples retain their distinction,
  including tuples inside P087's list. List/tuple subclasses are accepted; arrays,
  generators, and sets are not substitutes for the specified containers. Boolean
  results must be booleans (NumPy boolean scalars are also accepted). Booleans are
  not accepted as numerical answers.
- Integer-valued answers use exact numerical equality, so an exactly equal real
  scalar such as `2.0` is accepted for `2`. Standard `numbers.Integral` and
  `numbers.Real` scalars, including NumPy scalar numbers, are supported. Real
  scalars are serialized as Python floats; integral scalars preserve arbitrary
  precision. P021 and P045 use `math.isclose` with relative tolerance `1e-9` and
  absolute tolerance `1e-12`, applied to each numeric element for P021. Order,
  length, and surrounding types still match exactly.
- Tests combine examples, targeted boundaries, exhaustive small domains where
  useful, and pseudorandom cases with a fixed seed per task. The same submission
  sees the same cases on every invocation. There are no tests of malformed inputs
  or undefined mathematical cases. The ranges below describe coverage, not an
  assertion that the problem has an unstated upper bound. Like any finite hidden
  suite, this provides evidence of correctness rather than a proof for every
  possible input.

## Per-task decisions

### P001 — `separate_paren_groups`

Inputs contain only `(`, `)`, and literal ASCII spaces, and are balanced after
spaces are removed. Empty and space-only strings represent zero groups. Return
an exact list of strings in input order, splitting at each return to depth zero
and preserving nested structure. Other whitespace and unbalanced strings are
outside the tested domain. Coverage includes all balanced strings through six
pairs, randomly spaced concatenations, nesting depth 400, and many adjacent
groups.

### P003 — `below_zero`

Inputs are finite lists of signed integers, including empty lists and zeros.
The balance starts at zero; strictly negative *anywhere* means `True`, even if it
later recovers. Touching zero is allowed. Return a boolean. Tests include all
lists of length zero through five over `{-2, 0, 2}`, recovery after a deficit,
large exact integers, and a deficit after 4,000 safe operations.

### P021 — `rescale_to_unit`

Inputs have at least two finite numeric values and at least two distinct values.
The affine transform is `(x - min) / (max - min)` in the original order; repeated
values are preserved. All-equal lists are excluded because no such transform can
map their minimum to zero and maximum to one. NaN, infinity, and inputs whose
range overflows are excluded. Return a list of the same length with the common
floating tolerance. Tests include descending and unsorted values, duplicate
extrema, negative ranges, tiny/large scales, narrow ranges at a large offset, and
lists up to 2,000 values.

### P044 — `change_base`

Use nonnegative integer `x` and integer bases 2 through 9. Bases zero/one do not
define the requested positional representation; negative numbers/sign formatting
are unspecified and excluded. Return the canonical digit string without leading
zeros; zero is `"0"`. Test every number 0–64 in every base, numbers immediately
around powers, and random integers through 256 bits. Comparisons are exact.

### P045 — `triangle_area`

Side and height are positive finite real numbers; area is `a * h / 2`. Tests use
integer and fractional dimensions with finite products. Negative dimensions and
degenerate zero dimensions are left outside the chosen geometric domain. Return
a real numeric scalar with the common floating tolerance. Coverage catches both
missing division and integer truncation, and includes disparate scales and areas
up to approximately `5e199`.

### P049 — `modp`

Use integer `n >= 0` and integer `p >= 1`; return the least nonnegative residue of
`2**n` modulo `p`. In particular, `modp(0, 1) == 0`. Negative exponents and
nonpositive moduli are excluded. Answers compare exactly. Tests include small
exhaustive combinations, all supplied examples, even and composite moduli,
moduli above floating-point exactness, and exponents up to 1,000,000. The suite is
small enough to allow a straightforward loop of modular doublings; it does not
require a particular algorithm.

### P051 — `remove_vowels`

Remove ASCII `a e i o u` in both cases, preserving every other character and its
position. `y` is not a vowel here. Accented letters are preserved because no
language-specific vowel classification is specified. Inputs may be empty and may
contain punctuation, digits, Unicode, and whitespace. Return an exact string.
Tests cover each ASCII letter separately, mixed case, embedded newlines/tabs,
all-vowel strings, and long repeated text.

### P068 — `pluck`

Use lists of nonnegative integers with length zero through 10,000. The explicit
empty example takes precedence over the conflicting lower bound of one. Zero
is even. Return `[smallest_even_value, first_index_of_that_value]`, or `[]` if
there is no even value. Both container and numbers compare exactly. Coverage
includes small exhaustive lists, ties, odd-only inputs, large integers, and
10,000-element lists with a qualifying node only at the end.

### P079 — `decimal_to_binary`

Use nonnegative integers. Return `"db" + canonical_binary_digits + "db"`; zero is
`"db0db"`. Negative inputs would require a nonbinary sign and are not specified,
so they are excluded. Compare exact strings. Coverage includes 0–256, boundaries
around powers of two, and random values through 256 bits.

### P087 — `get_row`

Use nested integer lists, including an empty outer list, empty rows, ragged rows,
negative values, and repeated targets. Include every matching coordinate, with
zero-based rows ascending and columns descending within each row. Return exactly
a list of two-element tuples. Small exhaustive row combinations and longer rows
with many matches catch missed duplicates and incorrect ordering.

### P091 — `is_bored`

Split sentences at every `.`, `?`, or `!`; leading/trailing/repeated delimiters
may create empty sentences, which do not count. A sentence counts when its first
whitespace-separated word is exactly capital `I`. Leading whitespace is ignored,
including tabs and newlines, and an undelimited final sentence counts. A sentence
consisting only of `I` counts; `Ice`, `Inside`, lowercase `i`, `I'm`, and `I’m` do
not. Punctuation other than the three stated delimiters is not stripped from a
word. Return an exact integer count. Tests cover all these distinctions, repeated
delimiters, and occurrences of `I` later in a sentence.

### P097 — `multiply`

Inputs are signed integers. A unit digit is `abs(value) % 10`, consistent with
the negative example. Return the exact product of the two unit digits. Tests
cover all sign combinations, zero, every pair in `[-15, 15]`, large values, and
integers much larger than a machine word.

### P108 — `count_nums`

Use integer lists, including empty lists and zero. For a negative number only
its most significant digit is negated; the remaining digits stay positive.
Count elements whose resulting sum is strictly greater than zero. Duplicates
count separately. Return an exact integer. Single-element tests from -250 to
100 distinguish incorrect sign treatment and `>= 0`; larger examples include
internal zeros, long signed integers, and repeated mixed lists.

### P117 — `select_words`

Inputs contain ASCII letters and literal spaces. Words are nonempty sequences
between spaces; repeated/leading/trailing spaces do not create empty words.
Use nonnegative integer `n`, including zero under the convention that natural
numbers include zero. ASCII letters other than `a e i o u`, case-insensitively,
are consonants, so `y` is a consonant. Preserve each selected word's spelling,
order, and duplicates in an exact list of strings. Tests include uppercase
vowels, no-consonant words, empty/space-only strings, repeated words, and counts
too large to match. Punctuation and non-ASCII letters are excluded.

### P122 — `add_elements`

Follow the explicit bounds: 1–100 integer elements and `1 <= k <= len(arr)`.
Consider exactly the first `k` elements. **The minus sign is not a digit**:
values from -99 through 99 inclusive have at most two digits, including zero.
Thus `-99` qualifies and `-100` does not. Using `len(str(value))` without removing
the sign is rejected. This follows the wording rather than assigning the minus
sign the status of a decimal digit. Return the exact sum, retaining each value's
sign. Tests emphasize ±9, ±10, ±99, ±100, cutoff positions, huge excluded values,
and maximum-length lists.

### P129 — `minPath`

Use square grids of size at least two, containing each integer 1 through `N*N`
exactly once, and positive integer `k`. Return an exact list of `k` visited values.
Cells may be revisited; only shared-edge neighbors are legal. Lexicographic
minimality forces the starting value to be 1 and each subsequent value to be the
smallest legal neighbor: every prefix has a continuation because revisits are
allowed. This also explains why a correct answer alternates between 1 and its
smallest neighbor. The oracle performs the neighbor walk directly. Tests cover
all 24 two-by-two permutations at several lengths, every possible location of 1
in sizes 3–5, random grids through size 8, a globally small but nonadjacent 2,
odd/even lengths, and length 1,001. A separate development check enumerates all
paths in small grids to validate the oracle.

### P140 — `fix_spaces`

Operate on maximal runs of literal ASCII space. Length one becomes `_`, length
two becomes `__`, and any run of length at least three becomes one `-`. Treat
each run independently, including leading/trailing runs. Preserve tabs,
newlines, underscores, hyphens, Unicode, and all other characters. Return an
exact string. Tests include every run length 0–30 in several positions, mixed
runs in one string, whitespace that is not space, and a 10,000-space run.

### P142 — `sum_squares`

Use finite lists of integers, including empty lists. Indexing starts at zero.
Square entries at indices divisible by three, including zero; otherwise cube
entries at indices divisible by four; otherwise keep the original value. At
indices divisible by both, squaring takes precedence. Return the exact integer
sum; mutation of the input is neither required nor prohibited. Tests isolate
every index through 48 using positive and negative values, so index zero and
multiples of 12 cannot be hidden by cancellation. Larger exact integers test
precision.

### P148 — `bf`

Planet names are exactly the eight case-sensitive names listed in the statement.
Return a tuple of planets strictly between the endpoints, always in order away
from the Sun, regardless of argument order. Equal or adjacent endpoints yield
`()`. Any invalid name, including wrong case or extra whitespace, yields `()`.
The example `("Venus")` is treated as informal notation: the explicit tuple
requirement means the one-element answer is `("Venus",)`, not a string. Tests
cover all 64 valid ordered pairs and invalid names in either position.

### P150 — `x_or_y`

Use integer `n`, `x`, and `y`, consistent with the examples. A prime is an integer
at least two with no positive divisors except one and itself; negatives, zero,
and one are not prime. Return the exact selected value, not a boolean or a
primality flag. Tests cover `n` from -20 through 500, perfect squares, products of
odd primes, several Fermat pseudoprimes/Carmichael numbers, primes up to 104,729,
and squares up to 994,009. Values for `x` and `y` include zero, negatives, and
large exact integers, with distinct values in the diagnostic cases.

## Validation

Run `python3 -m unittest -v test_verifier` from this directory. The suite checks
separately written correct implementations for all 20 tasks and two deliberate
bugs per task. It also checks floating tolerance, allowed input mutation,
dataclasses/imports, standard-output/error noise, NumPy scalars when installed,
invalid API arguments, syntax errors, missing/noncallable functions, wrong
signatures, exceptions, process exits, malformed return types, NaN/infinity,
cyclic/oversized results, memory exhaustion, CPU loops, sleeping functions, and
successful grading after a timeout. Hand-calculated oracle landmarks and
exhaustive short-path enumeration provide checks independent of the main answer
formulas. No performance claim depends on downloading or installing anything.
