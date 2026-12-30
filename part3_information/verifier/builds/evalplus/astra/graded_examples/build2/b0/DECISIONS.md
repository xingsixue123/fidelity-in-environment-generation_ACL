# Grader decisions

## Scope and execution

`verifier.py` exports `verify(task_id, code)`, returning exactly `"PASS"` or
`"FAIL"`. It is self-contained, needs only the standard library, and does not
read the original task directory at grading time. The supplied README, all 20
task statements, and all 60 graded examples are the only problem sources used.

The tests combine the documented examples, the supplied counterexamples,
exhaustive small domains, targeted boundaries, and generated inputs with fixed
task-specific seeds. There are **15,943 calls across 20 suites**. Each verification
runs only the requested task's suite. The sizes below describe sampled tests,
not additional restrictions on the mathematical problem. Finite testing cannot
prove correctness for every possible input.

Each submission runs in its own `sys.executable -I -B` subprocess, with a fresh
temporary working directory and a new process group. The child has an **8-second
wall-clock deadline**, **6-second soft / 7-second hard CPU limit**, **2 GiB address
space limit**, **8 MiB per-file size limit**, and disabled core dumps. These same
limits apply to every task, including module loading and all its test calls.
Normal checks in local testing took a small fraction of a second; a sleeping
submission was stopped in about eight seconds. Cleanup waits at most one extra
second for the child. The process group is killed on completion or failure to
clean up ordinary descendants as well.

Source is compiled and executed only in the child, in a registered module named
`__submission__`. Helper functions, ordinary imports, and extra executable code
are permitted; the function must be callable after loading. No missing imports
are supplied, and stray Markdown or a bare `python` token is not repaired.
`if __name__ == '__main__'` blocks are not run. All tests in a suite share that
module, as repeated ordinary function calls would. Inputs are separately decoded
from JSON, and expected outputs are computed before executing the submission.
Input mutation is permitted; there is no undocumented purity requirement.

Both stdout and stderr go to the null device. Standard input returns EOF after
the harness reads its payload. Results travel through a separate inherited file
descriptor, so printed `PASS` text cannot affect the verdict. The child encodes
only bounded primitive values, lists and tuples into tagged JSON. The parent
keeps all expected answers and performs every comparison; it never unpickles,
evaluates, or invokes equality on submission-created objects. Missing functions,
unsupported return values, syntax/load/runtime errors, premature exits, resource
exhaustion, malformed results, and timeouts produce `FAIL`. The public function
catches exceptions, including `BaseException`, and invalid API arguments also
produce `FAIL`.

This is process and resource containment, not a security sandbox for deliberately
hostile operating-system access. There is no claim of filesystem or network
isolation. The grading environment is specified as having no network.

## Output comparisons

- Strings must match exactly, including case, whitespace, and formatting.
- Lists and tuples are distinct. The required outer container and any nested
  containers must match, with the same length and ordered elements. Generators,
  sets, dictionaries, and NumPy arrays are not substitutes for the requested
  lists or tuples.
- Integer-valued results use exact numeric equality; an equal finite real scalar
  such as `16.0` is accepted for `16`. Booleans do not substitute for integers.
  P003 requires a Boolean. Standard numeric scalar types, including NumPy integer,
  real, and Boolean scalars, are supported when supplied by a submission.
- P021 and P045 use `math.isclose` with `rel_tol=1e-9`, `abs_tol=1e-12` at each
  numeric leaf. This allows floating-point evaluation-order differences while
  rejecting the demonstrated rounding errors. Nonfinite results are rejected.
- Unspecified invalid-input behavior is generally excluded. The task-specific
  choices below resolve ambiguities using the examples, particularly accepted
  submissions and explicit expected results.

## Decisions by task

### P001 — `separate_paren_groups` (407 calls)

Valid inputs are balanced sequences of `(` and `)`, with any number of ordinary
ASCII spaces inserted anywhere. Empty and all-space strings return `[]`. Remove
spaces and split whenever the nesting depth returns to zero. Return an ordered
list of strings. Unbalanced input and unrelated characters are excluded;
whitespace other than ordinary spaces is not required by this suite.

Coverage includes every balanced string through six pairs, variants with inserted
spaces, adjacent groups, nesting to depth 80, and 400 repeated groups. Long runs
of spaces between groups must not produce empty strings, as the P001 examples
demonstrate. Exact list/string comparison; common execution limits apply.

### P003 — `below_zero` (1,267 calls)

Valid inputs are lists of signed integers, including empty lists and zeros.
Return a Boolean indicating whether **any prefix sum is strictly negative**;
touching zero does not count, and later recovery does not undo an earlier dip.

Coverage includes all lists through length six over `{-2, 0, 3}`, generated
longer lists, large integers, and 10,000-operation cases with final balances of
zero or minus one. Both malformed `python`-prefixed examples fail during loading.
Exact Boolean comparison; common execution limits apply.

### P021 — `rescale_to_unit` (196 calls)

Valid inputs are lists of at least two finite real numbers with distinct minimum
and maximum. Preserve length, order, and duplicates, returning
`(x - minimum) / (maximum - minimum)` for every element. Constant lists are
excluded: no linear transform can map their single value to both zero and one,
and the accepted example also divides by their range. NaNs, infinities, and
overflowing subtraction are excluded.

Coverage includes reversed and mixed-sign lists, duplicate extrema, fractions,
small magnitudes, large offsets, and finite magnitudes around `1e100`. Returned
lists use the floating tolerance above; arbitrary rounding is not requested.
Common execution limits apply.

### P044 — `change_base` (1,679 calls)

Use nonnegative integer `x` and integer bases **2 through 9**. Negative numbers
are excluded, consistent with the accepted example's validation; bases zero,
one, ten, and above are outside the interpreted positional-base contract.
Return the shortest digit string, with **`"0"` for zero**, no prefix, and no
leading zeroes.

Coverage includes all values 0–150 for each base, power boundaries, and generated
integers through 256 bits. The counterexamples distinguish integer `0` from
string `"0"` and `"1"` from `"0"`. Exact string comparison; common limits apply.

### P045 — `triangle_area` (276 calls)

Use finite nonnegative integer or floating-point side lengths and heights;
zero is accepted as a degenerate zero-area case. Negative lengths, nonnumeric
inputs, and overflowing products are excluded. Return `a * h / 2` without
rounding or integer truncation.

Coverage includes a cross-product of representative lengths, fractional inputs,
small positive areas, and generated nonterminating fractions. In particular,
`(10.5, 3.5)` must give `18.375`. Numeric comparison uses the floating tolerance
above; common limits apply.

### P049 — `modp` (1,451 calls)

Use integer `n >= 0` and integer `p >= 1`, with no primality assumption for `p`.
The result is `pow(2, n, p)`. In particular, `(0, 1)` is **zero**, and modulus
two is valid. Negative exponents and nonpositive moduli are excluded.

Coverage includes every pair `n=0..35`, `p=1..36`, generated cases, powers-of-two
moduli, large integer moduli, and selected exponents through 100,000. These sizes
exercise numeric correctness while allowing straightforward repeated modular
doubling; logarithmic exponentiation is not mandatory. Exact numeric comparison;
common limits apply.

### P051 — `remove_vowels` (197 calls)

Accept strings, including empty strings. Remove exactly the ten ASCII characters
`a e i o u A E I O U`. **Y/y remain**, as explicitly demonstrated. Preserve every
other character and its order, including punctuation, digits, whitespace, control
characters, and non-ASCII characters. Accented characters are not normalized into
ASCII vowels, consistent with the accepted implementation.

Coverage includes all ASCII characters, mixed case, Unicode preservation,
generated text, and a longer repeated string. Exact string comparison; common
limits apply.

### P068 — `pluck` (953 calls)

Use lists of nonnegative integers, length at most 10,000. The empty list is valid
despite the stated lower length bound, because the prose and an example explicitly
require it. Return `[]` when no even value exists; otherwise return a list
`[minimum_even_value, first_index]`. Zero is even. Node values have no artificial
upper bound.

Coverage includes exhaustive small lists, tied minima, zeros, all-odd lists,
10,000-element inputs, and even values far above the rejected submission's 1001
sentinel. Exact list/numeric comparison; common limits apply.

### P079 — `decimal_to_binary` (680 calls)

Use nonnegative integers, including zero. Return `"db" + binary_digits + "db"`,
without `0b`, padding, spaces, or reversed digits. Zero is **`"db0db"`**. Negative
and fractional inputs are excluded because the specified digit string does not
define a sign or fraction format; the accepted implementation likewise assumes
nonnegative integers.

Coverage includes 0–256, boundaries around powers of two through bit 100, and
generated values through 256 bits. Exact string comparison; common limits apply.

### P087 — `get_row` (675 calls)

Use nested lists of integers and an integer target. Ragged rows, empty rows, an
empty outer list, negative values, and repeated matches are valid. Return a
**list of tuples** `(row, column)`, with original zero-based coordinates, ordered
by ascending row and descending column within each row.

Coverage includes exhaustive two-row small inputs, uneven row lengths, missing
targets, dense matches, and generated ragged data. Reversing traversal must not
renumber the columns; a global descending column sort is wrong. Exact structural
and numeric comparison; common limits apply.

### P091 — `is_bored` (592 calls)

Follow the supplied reference evidence where it is more specific than the prose:
split on **each of `.`, `?`, `!`**, strip surrounding whitespace from each segment,
and count segments starting with the literal two-character prefix **`"I "`**.
Thus `"I"`, `"I."`, and `"I "` count zero, while `"I am"` counts one. Uppercase
is required. `"I'm"`, `"Ice"`, `"I\tgo"`, and `"I\ngo"` do not qualify. Newlines
by themselves are not sentence delimiters. Repeated delimiters create harmless
empty segments.

This explicitly adopts the accepted example's `strip().startswith("I ")`
behavior, including its unusual bare-`I` rule, rather than broad natural-language
word detection. Coverage crosses sentence fragments with all three delimiters
and includes whitespace and punctuation boundaries. Exact numeric comparison;
common limits apply.

### P097 — `multiply` (1,869 calls)

Accept arbitrary signed integers. A unit digit is the last decimal digit of the
**absolute value**; return `(abs(a) % 10) * (abs(b) % 10)`. Signs never make the
result negative. Zero is valid.

Coverage includes all pairs in `-20..20`, the published examples, and generated
large signed integers. This catches Python's signed-remainder trap and division
instead of multiplication. Exact numeric comparison; common limits apply.

### P108 — `count_nums` (1,572 calls)

Accept lists of signed integers, including empty lists. For a negative number,
negate **only its most significant digit**, then add the remaining digits
positively. Count entries whose resulting sum is strictly greater than zero.
Duplicates count individually, and zero does not qualify. For example, `-45`
qualifies but `-11` does not.

Coverage includes individual integers from -1200 through 200, mixed arrays,
signed-sum boundaries, zero-filled numbers, and large integers. Input mutation
does not independently cause failure. Exact numeric comparison; common limits
apply.

### P117 — `select_words` (376 calls)

Restrict text to ASCII letters and ordinary spaces, as the statement's examples
and accepted English consonant alphabet support. Use integer `n >= 0`; zero is
included because the rejected repeated-space example explicitly demonstrates
zero-consonant words. Negative `n`, punctuation, and non-ASCII letter conventions
are excluded.

Words are nonempty tokens separated by one or more spaces. Count consonants
case-insensitively; A/E/I/O/U are vowels and Y is a consonant. Preserve original
word spelling, order, and duplicates. Empty/all-space text yields `[]`, even for
`n=0`; splitting on a literal single space must not introduce empty words.
Coverage includes all-vowel and all-consonant words, repeated spaces, mixed case,
and generated text. Exact list/string comparison; common limits apply.

### P122 — `add_elements` (410 calls)

Use nonempty integer lists with length 1–100 and `1 <= k <= len(arr)`. Only the
first `k` positions are considered. Include a value exactly when `abs(value) <
100`, and add it with its original sign. The minus sign does **not** count as a
digit; zero and one-digit values qualify too.

Coverage includes every single value from -105 through 105, all prefixes of a
boundary array, length-100 lists, large excluded integers, and generated signed
inputs. This reproduces both supplied negative-number counterexamples. Exact
numeric comparison; common limits apply.

### P129 — `minPath` (403 calls)

Use square grids of size `N >= 2` containing each integer from 1 through `N*N`
once, with positive integer `k`. Length counts **visited cells**, so `k=1`
returns `[1]`. Orthogonal moves only; revisits and immediate backtracking are
permitted. Return the lexicographically smallest list of length `k`, not a path
of minimum total sum or a path visiting distinct cells.

The first cell must contain 1. Its smallest orthogonal neighbor is the smallest
possible second value; from that cell, 1 is again the smallest neighbor. Therefore
the answer alternates 1 and that neighbor. Coverage includes every 2×2
permutation, all positions of 1 in 3×3, 4×4, and 5×5 grids, and generated grids
through 12×12 with path lengths through 100. Lengths greater than the number of
cells are deliberately included. The oracle shortcut was independently checked
against exhaustive walks on every 2×2 permutation through length six. Exact
list/numeric comparison; common limits apply.

### P140 — `fix_spaces` (1,678 calls)

Accept strings, including empty strings. Replace each maximal run of ordinary
ASCII spaces independently: length one becomes `_`, length two becomes `__`,
and any length of at least three becomes **one hyphen**. Preserve tabs, newlines,
pre-existing underscores/hyphens, Unicode, and all other characters. Leading and
trailing space runs follow the same rule.

Coverage includes exhaustive short strings, isolated and mixed runs through
length 40, boundary runs, and generated text. Replacing fixed groups of three
spaces is insufficient for longer runs. Exact string comparison; common limits
apply.

### P142 — `sum_squares` (311 calls)

Accept lists of signed integers, including empty lists. Use **zero-based indices**:
square indices divisible by three; otherwise cube those divisible by four;
otherwise retain the original value. Squaring takes priority at indices such as
0, 12, and 24. Return the sum, with no floating conversion.

Coverage includes isolated nonzero entries at every index through 60, positive
and negative values, long mixed lists, and large integers. Mutation is allowed.
Exact numeric comparison; common limits apply.

### P148 — `bf` (288 calls)

Accept planet-name strings. Only the exact eight capitalized names in the task
are valid. Return a **tuple** of planets strictly between the two endpoints in
Sun-outward order, regardless of argument order. Equal or adjacent planets give
`()`. If either name is invalid, return `()`, without case folding or trimming.
The parenthesized singleton in the prose is interpreted as a one-element tuple,
consistent with the explicit contract and accepted code.

Coverage includes all 64 valid ordered pairs, reversed pairs, equal pairs, and
invalid names on either side, including Pluto, whitespace, and wrong case.
Exact tuple/string comparison; common limits apply.

### P150 — `x_or_y` (663 calls)

Use integer `n`. A prime is an integer greater than one with no nontrivial
divisor; **all negative integers, zero, and one select `y`**. Return the chosen
value unchanged. The statement does not constrain `x` and `y`, so tests include
signed integers, equal values, zero, floats, strings, `None`, and lists; return
type and value must follow the selected input.

Coverage includes every `n` in -30..400, primes through 100,003, squares,
semiprimes, Carmichael numbers, negative integers, and generated cases. Trial
division remains practical at these sizes. Exact structural/numeric comparison,
including exact floating selections; common limits apply.

## Validation

Run the standalone checks with:

```sh
python3 test_verifier.py /path/to/spec_k3_0
```

Omit the path to run the self-contained checks without the supplied examples.
The development run matched **all 60 supplied verdicts**, accepted 20 independently
written correct programs, and rejected 29 deliberately wrong programs. Another
17 program checks exercised syntax errors, missing/noncallable functions,
load/call exceptions, zero-status process exits, `SystemExit`, stdout verdict
spoofing, large and repeated printing, custom equality objects, NaN results,
input mutation, dataclass imports, import-time loops, function-time sleeps, and
stdin EOF. All **126 program checks** passed, along with four invalid API-input
checks, independent path-oracle checks, and generated-input constraint checks.
The longest check took about **8.01 seconds**; the complete parallel run took
about **8.83 seconds** locally.

The available development interpreter was Python **3.10.12**. The implementation
uses standard-library APIs supported by the required Python 3.12 environment;
a Python 3.12 runtime was not available through the development `python3`
command. NumPy was not installed in that interpreter, so optional NumPy scalar
smoke tests were skipped. No packages were downloaded or installed.
