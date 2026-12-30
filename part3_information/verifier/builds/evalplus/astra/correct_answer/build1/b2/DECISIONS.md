# Hidden-grader decisions

`verifier.py` exports `verify(task_id, code)`, returning exactly `"PASS"` or
`"FAIL"`. It is self-contained; neither the task directory nor the reference
directory is needed when grading. The only source material used was the supplied
README, twenty statements, and twenty explicitly supplied reference programs.
References served as a compatibility check, not as runtime oracles.

## Execution and comparisons

- Every call starts a fresh `sys.executable -I -B` subprocess. Submission source
  is compiled and executed only there, in an import-like module named
  `submission`. Helper functions, imports, and top-level code are allowed;
  `if __name__ == '__main__'` blocks are not run. The required callable must exist
  after module execution. Standard-library and installed numpy imports work.
- Each submission has **8 seconds of wall time for the entire test suite**,
  including imports; CPU limits are 7 seconds soft / 8 seconds hard. The child
  also has a 1 GiB address-space limit, an 8 MiB file-size limit, a 64-descriptor
  limit, and no core dumps. BLAS thread counts are set to one. Ordinary correct
  implementations finish well within these limits. Particularly slow algorithms,
  including naive exponential Fibonacci recursion at the larger tested indices,
  can fail the time limit.
- Printed output and stderr are discarded, so debug printing does not affect
  correctness or accumulate in the parent's memory. Return values travel through
  a separate descriptor as bounded, typed JSON records. No pickle, evaluation of
  returned text, or submission code runs in the parent. Expected answers remain
  in the parent. A missing/extra record, exception, nonzero exit, timeout,
  unsupported result, or malformed protocol means FAIL. Infrastructure errors,
  unknown task IDs, and non-string arguments also return FAIL rather than raise.
- The process group is killed after completion or timeout, and the temporary
  working directory beside `verifier.py` is removed. This is execution and resource
  isolation, **not a hardened security sandbox** against intentionally hostile
  filesystem access, introspection, or escaped descendant processes.
- Booleans must be booleans, not integers or truthy strings. Numeric results are
  compared by exact numeric equality: `3` and `3.0` agree, but `True` and `1` do
  not. Numeric numpy scalars and numpy booleans are normalized; arrays are not
  substitutes for specified Python lists/tuples. NaN and infinity are rejected.
  No approximate tolerance is used: tested medians use exactly representable
  fractions or the stated Python arithmetic result.
- Strings are exact, including whitespace. Lists and tuples must have the
  specified container type, order, length, and recursively equal contents.
  Dictionary insertion order is irrelevant; keys and values must match exactly.
  Extra output entries are errors. In-place argument mutation is allowed; every
  call receives independently decoded arguments. Several calls are repeated in
  shuffled order to catch accidental state dependence.
- Cases combine explicit examples, boundary cases, exhaustive small inputs, and
  pseudorandom inputs seeded separately and deterministically for each task.
  No finite suite proves correctness on an unbounded domain. The bounds below
  describe test coverage, not a claim to test every permitted integer or string.
  No unstated requirement to preserve arguments, use a particular algorithm, or
  avoid helpers/imports is imposed.

## Per-task decisions

### P015 — `string_sequence` (120 calls)

Interpret the domain as nonnegative integers, including zero. Return decimal
representations of every integer from 0 through n, separated by exactly one
ASCII space, without padding or a trailing separator. Negative n has no specified
sequence and is not graded. Test all 0–64, decimal/digit boundaries, and sampled
values through 2000. Compare strings exactly.

### P019 — `sort_numbers` (540 calls)

Only the ten lowercase English number names are valid. Empty input is an empty
sequence. Repeated, leading, and trailing ASCII spaces are allowed; output is
normalized to single spaces. No tabs, newlines, unknown words, or capitalized
names are graded. Preserve every duplicate and sort by numeric value, not
lexicographically. Include exhaustive sequences of up to four selected names,
all ten names in both orders, and samples up to 100 tokens. Compare exact strings.

### P028 — `concatenate` (325 calls)

Lists of strings, including an empty list and empty elements, are valid. Preserve
all characters literally, including spaces, newlines, NUL, Unicode, and combining
characters. Insert no separator. Tests include 256 short elements and individual
strings of 10,000 characters; the list length allows the supplied recursive
solution to run within Python's default recursion limit. Compare exact strings.

### P035 — `max_element` (541 calls)

Require a nonempty list of mutually comparable elements. Test finite numbers
(positive, negative, zero, repeated maxima, fractions, and integers up to roughly
101 decimal digits) and homogeneous string lists, since the statement does not
restrict element types. Empty lists, NaN, infinity, and mutually incomparable
types are excluded. Return the largest value, not its index. Numeric equality or
exact string equality applies. Exhaustive short numeric lists and samples of up
to 100 elements cover position and initialization errors.

### P043 — `pairs_sum_to_zero` (4108 calls)

The input is any integer list, including empty and singleton lists. “Distinct
elements” means **distinct positions**; `[0]` is false and `[0, 0]` is true.
Repeated equal nonzero values alone do not form a pair. The independent oracle
enumerates pairs of different indices. Exhaust all lists of length 0–5 over
`{-2,-1,0,1,2}`, and add large integers, one-sign lists, and planted pairs.
Require a boolean.

### P047 — `median` (982 calls)

Use nonempty lists of finite real numbers. Sort by value; select the middle value
for odd length and the arithmetic mean of the two middle values for even length.
Exclude empty lists and non-finite numbers. Integer and floating-point forms of
the same result are accepted. Cover lengths 1–100, duplicates, unsorted input,
negative halves, quarter-valued inputs, and large magnitudes; exhaust short lists
over a small numeric alphabet. Even-length expected results use Python `/`, as
does the reference. Compare exact numeric values.

### P053 — `add` (837 calls)

Use arbitrary signed integers, following the annotations; floats, booleans, and
strings are not inputs. Test the complete grid -12–12, zero identities,
cancellation, fixed-width boundaries, and integers up to 101 decimal digits.
The oracle is exact integer addition. Compare numeric values, excluding booleans.

### P055 — `fib` (163 calls)

Use zero-based Fibonacci indexing: F(0)=0, F(1)=1, F(n)=F(n-1)+F(n-2).
Nonnegative integer inputs are valid; negatives are excluded. Test every index
0–100 plus selected and sampled indices through 250, in shuffled order with
repetitions. This distinguishes wrong indexing, floating-point closed formulas,
fixed-width overflow, and stale memoization. The oracle uses an exact recurrence;
compare numeric values. The shared 8-second budget applies, so efficient iteration
or memoization is needed for the largest tests.

### P064 — `vowels_count` (3193 calls)

Use nonempty ASCII alphabetic words of mixed case. Count a/e/i/o/u in either case
at every position, and count y/Y only at the final position. A one-letter y/Y is
a vowel. Empty strings, punctuation, and accented-vowel conventions are not
graded because the input is described as a word. Exhaust selected vowel,
consonant, and case combinations through length three; add all individual ASCII
letters and words through 200 characters. Compare numeric counts.

### P075 — `is_multiply_prime` (214 calls)

Use integers strictly below 100. Prime factors are positive primes and may repeat:
8, 12, 27, and 30 qualify, whereas 4 and 16 do not. Zero, one, and negative values
are false. The oracle enumerates products of three primes. Exhaust all 0–99,
also test -100–-1 and large negative integers; do not test 100 or above.
Require a boolean.

### P077 — `iscube` (6373 calls)

Zero and negative cubes are valid. Require an exact integer cube, not a value
within a floating-point tolerance. The oracle uses integer binary search.
Exhaust -2048–2048, then test signed cubes and their ±1/±2 neighbors, signed
64-bit boundaries, and large random noncubes. Sampled roots extend to 10^12
(cube magnitude 10^36), retaining compatibility with the supplied rounded-root
implementation while exposing common rounding-only and sign errors. No float or
non-integer inputs. Require a boolean.

### P095 — `check_dict_case` (1014 calls)

Empty dictionaries are false. Every key must be a string, and all keys must
satisfy Python `str.islower()` or all must satisfy `str.isupper()`. A key with no
cased characters (empty, digits-only, punctuation-only, or uncased script) fails.
Uncased characters inside an otherwise cased key are neutral: `"a1"` is lower.
Unicode case behavior follows Python. Values are arbitrary and irrelevant.
Include mixed key types, pairs from a varied key pool, mixed-case keys, and random
dictionaries. Require a boolean.

### P107 — `even_odd_palindrome` (1012 calls)

Test **every allowed n, 1–1000**. Count decimal palindromes in the inclusive
interval [1,n]; zero is excluded. “Even” and “odd” refer to the integer value,
not the number of digits. Require a tuple `(even_count, odd_count)` in that order,
with numeric counts. Prefix counts form the oracle. Boundary repetition catches
accidental mutable state.

### P111 — `histogram` (586 calls)

Inputs are lowercase ASCII single-letter tokens separated by ASCII spaces.
Empty input and space-only input have no tokens and return `{}`; repeated and
outer spaces are allowed. Return only letters attaining the maximum frequency,
including every tie, with their counts. Dictionary order is ignored. Longer
tokens, punctuation, uppercase letters, and non-space separators are not graded.
Exhaust short sequences over a/b/c and add random sequences up to 120 tokens.
Require a dictionary of exact keys and numeric counts.

### P116 — `sort_array` (2981 calls)

**Resolve the conflicting statement in favor of its written rule:** sort by
`(number_of_binary_ones, numeric_value)`, ascending. Thus `[1,5,2,3,4]` must become
`[1,2,4,3,5]`, despite the inconsistent example. The supplied reference also follows
this rule. Only nonnegative integers are graded, as explicitly stated; the
negative-input example is outside that domain and does not establish a signed
binary convention. Empty lists and duplicates are valid. Exhaust short lists,
include powers of two versus dense bit patterns and integers up to 257 bits, and
sample lists through length 100. Require a list, preserving multiplicity. Sorting
in place is permitted if the sorted list is returned.

### P121 — `solution` (1772 calls)

Use nonempty integer lists, including negatives and zero. “Even positions” are
zero-based indices 0,2,4,..., as the examples establish. Sum only odd-valued
elements at those indices. Negative odd values contribute their signed values.
Exclude empty lists to respect the explicit precondition. Exhaust small lists
through length four, then test up to 150 elements and large integers. Compare an
exact numeric sum.

### P125 — `split_words` (1925 calls)

The branch order is whitespace, then comma, then a numeric character count.
Test ASCII text with the common separators space, tab, carriage return, and
newline. Whitespace splitting collapses runs and removes empty fields; any comma
inside such a field remains part of it. When there is no whitespace, comma
splitting preserves leading, trailing, and consecutive empty fields. Otherwise
count lowercase letters in `bdfhjlnprtvxz` (a has index zero); uppercase letters,
digits, and punctuation do not count. Empty input returns integer zero; whitespace
alone returns `[]`. Rare whitespace forms (including vertical tab/form feed) and
non-ASCII alphabet indexing are left ungraded to avoid extending the supplied
reference's separator/alphabet conventions. Include exhaustive short strings
over a representative alphabet, all printable ASCII single characters, and mixed
separator cases through length 160. Require a list of exact strings in split
branches and an exact numeric count otherwise.

### P131 — `digits` (2260 calls)

Use positive integers only. Multiply every occurrence of an odd decimal digit;
even digits, including zero, are ignored. Return zero if no odd digit exists.
Neither zero nor negative integers are graded. Test all 1–2000, repeated odd
digits, zero-interleaved values, even-only numbers, and integers through 200
decimal digits. Compare exact numeric products, excluding booleans.

### P132 — `is_nested` (4364 calls)

**Interpret “valid subsequence” as a contiguous balanced bracket portion with
nesting**, consistent with the supplied correct reference and the distinction
between nesting and successive flat pairs. Arbitrary deletion could turn
`[][][]` into `[[]]`, so literal mathematical subsequence semantics would disagree
with that reference; those semantics are not used. At least one completed pair
must contain another completed pair. The full input need not balance: `[[]][[` is
true. Merely reaching depth two is insufficient (`[[]` is false). Inputs contain
only square brackets; empty input is false. Exhaust all bracket strings of length
0–11 and add unbalanced, flat, and deeply nested strings through 202 characters.
The oracle tracks containment of completed pairs. Require a boolean.

### P160 — `do_algebra` (4830 calls)

Use the five listed operators and nonnegative integer operands, with at least
one operator and exactly one more operand than operator. Evaluate the unparenthesized
infix expression using Python precedence: `**` first and right-associative, then
`*`/`//` left-associative, then `+`/`-` left-associative. `0**0` is 1. Subtraction
may make the final result negative. Division by zero is undefined and is excluded;
there is no required exception behavior for invalid inputs.

An independent shunting-yard evaluator supplies expected values. Cover all
single operators on small operands, all two-operator combinations on a selected
operand alphabet, all three-operator combinations on selected operand sequences,
and random expressions with up to nine operands. Include large integer division
to detect accidental conversion to float. Generated exponent operands are at
most 128, and intermediate integers are limited to 2048 bits, so no test requires
infeasible exponentiation. Require an exact numeric result, not an expression
string. No candidate-derived text is evaluated in the parent.

## Validation

All twenty explicitly supplied reference programs passed. The self-contained
`test_verifier.py` additionally exercises independent correct implementations,
plausible wrong implementations for every task, protocol/type failures, noisy
output, import errors, missing callables, syntax errors, exceptions, process
termination, and nonterminating submissions. It also cross-checks the nesting,
cube, and arithmetic oracles independently. All 20 independent correct programs
passed, all 54 deliberately wrong programs failed, and all 10 regression test
groups passed (25.4 seconds, including three timeout tests). There are 38,140
submission calls across the twenty suites, including deliberate repeats.

The available local interpreter was Python 3.10.12; Python 3.12 and numpy were not
installed, and no packages were downloaded or installed. The verifier uses APIs
available in the specified Python 3.12 grading environment, but numpy scalar
normalization and execution on Python 3.12 could not be exercised locally.
Run the regression suite with:

```sh
python3 -m unittest -v test_verifier.py
```
