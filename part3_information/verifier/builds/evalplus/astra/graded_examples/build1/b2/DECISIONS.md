# Grader decisions

## Contract and evidence

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"` for all twenty
listed tasks. It is self-contained and needs no adjacent data files. The only
task evidence used was the supplied README, task statements, and 60 graded
examples. No packages were installed and no outside sources were consulted.

The examples take priority when they explicitly contradict a statement or
demonstrate an additional input. Otherwise tests follow the stated operation.
Every supplied failing example is represented by its revealing input or an
equivalent distinction. The grader does not recognize source text or whitelist
the accepted examples.

Each suite combines examples, boundary cases, small exhaustive domains where
practical, and deterministic pseudorandom inputs. Five early calls are repeated
at the end. There are 11,891 function calls across all twenty suites. A fixed
seed per task makes verdicts reproducible. Coverage ranges
are test bounds, not claims that the mathematical function stops there. As with
any finite test suite, passing is evidence of correctness rather than a proof
for every possible input.

## Execution and comparison rules shared by every task

- Each `verify` call starts a fresh `sys.executable -I` subprocess. The submitted
  program is compiled and executed only there, in its own module namespace.
  Helpers, imports, global caches, decorators, and additional definitions are
  allowed. The requested function must exist and be callable. No missing imports
  or annotations are repaired: an unimported `List` fails at load time unless
  the submission itself uses postponed annotations.
- Loading and each function call, including normalization of its return value,
  have a **4-second wall-clock alarm**. A separate **12-second parent timeout**
  bounds the whole child, with a **10-second CPU limit** as a further guard.
  These limits apply to every task. Normal correct submissions took roughly
  0.02–0.07 seconds locally; a slow or stuck call generally fails after about
  four seconds. Killing and reaping adds at most approximately two seconds of
  cleanup waits, keeping calls below the requested approximate 30-second ceiling
  under ordinary system operation.
- Child address space is limited to 2 GiB; individual files and the aggregate
  result message to 4 MiB; open descriptors to 128. Core dumps are disabled.
  Common numerical-library thread counts are set to one. Submitted source is
  limited to 1 MiB in UTF-8. Excessive, cyclic, unsupported, or non-finite
  returned values fail. These bounds comfortably exceed all legitimate suite
  outputs.
- Both standard output and standard error go to `/dev/null`, including direct
  descriptor writes. Printing is allowed and never interpreted as a verdict.
  Results use a separate bounded file descriptor. JSON carries only primitive
  values and tagged containers; the parent never unpickles candidate objects.
  Expected answers remain in the parent and are not sent to the child.
- A private temporary working directory is created alongside `verifier.py` and
  removed afterward. The process group is killed on completion or timeout to
  clean up ordinary descendants. A fresh source file permits helpers such as
  `inspect` to locate the submission. This is process/resource isolation, not a
  full operating-system sandbox for intentionally hostile programs.
- Syntax errors, missing functions, exceptions, exits without complete results,
  resource exhaustion, hangs, invalid API arguments, and internal grader errors
  return `"FAIL"`. The public entry point catches `BaseException`. No candidate
  exception propagates to the caller.
- Every call receives freshly decoded arguments. Input mutation is permitted;
  changing the input alone without returning the required result is insufficient.
  State and caches may persist between calls within a submission.
- Strings compare exactly, including whitespace and Unicode. Lists and tuples
  must have the requested container kind, order, multiplicity, and recursively
  equal contents. Dictionaries compare by keys and values, without regard to
  insertion order; extra entries fail.
- Scalars use Python numeric equality, so `1`, `1.0`, and `True` compare equal
  where appropriate, as ordinary assertion-style reference checks would allow.
  NumPy scalar results are normalized to Python values; NumPy arrays do not
  substitute for a requested list or tuple. Integer answers must be exact,
  including large integers. **Only P047 floating expected answers** use
  `math.isclose(rel_tol=1e-9, abs_tol=1e-9)`.

## Per-task rules and coverage

### P015 — `string_sequence`

Inputs are nonnegative integers. Return decimal representations of all integers
from zero through `n`, inclusive, joined by exactly one ASCII space, with no
leading/trailing space. Negative inputs are not tested because the ascending
range is not specified for them. The suite covers 0–64 exhaustively, decimal
boundaries, and sampled values through 500. Comparison is exact string equality;
the shared 4-second call/12-second process limits apply.

### P019 — `sort_numbers`

Inputs contain only the ten lowercase English numeral words, separated by ASCII
spaces; the empty string, repeated separators, and surrounding spaces are
accepted. Output uses one space, orders by numeric value, and preserves every
duplicate. Unknown words, capitalization variants, and non-space delimiters are
not tested. Coverage includes all 100 ordered word pairs, reversed order, repeated
words, seven/eight ordering, and random multisets. Comparison is exact string
equality; shared limits apply.

### P028 — `concatenate`

Inputs are lists of strings, including empty lists and empty elements. Concatenate
in input order with no inserted delimiter or conversion of non-string objects.
Unicode, combining marks, tabs, newlines, NUL characters, duplicate strings, and
longer lists are included. Comparison is exact string equality; shared limits
apply. In particular, a submission that uses `List` without importing it fails
normally, as two graded examples require.

### P035 — `max_element`

Inputs are nonempty lists of integers or finite real numbers. Return the maximum
value; no behavior is imposed on empty lists, heterogeneous incomparable data,
NaN, or infinity. All-negative, singleton, equal-valued, fractional, large-integer,
ascending, descending, and shuffled lists are tested. The supplied 33-element
ascending example rejects exponential repeated recursion; lengths reach 129.
Comparison is exact numeric equality; shared limits apply.

### P043 — `pairs_sum_to_zero`

Inputs are integer lists, including empty lists. “Distinct elements” means
distinct positions: `[0, 0]` is true, `[0]` is false. As an explicit exception to
the nominal list type, **the empty string must also return false**, because a
graded example rejects a submission on precisely that call. Other non-list
inputs are not required. Coverage exhausts lengths 0–4 over `{-2,-1,0,1,2}` and
adds large integers, longer lists, and shuffled data. Results compare to a Boolean
by numeric equality; shared limits apply.

### P047 — `median`

Inputs are nonempty lists of integers or finite real numbers. Sort first; return
the middle element for odd length or the mean of the two middle elements for
even length. **`[-10, 4, 6, 1000, 10, 20]` has median `8.0`**, not the statement's
`15.0`; the rejecting and accepting examples establish this correction. Empty
lists and non-finite values are excluded. Small lists are exhaustively enumerated,
with additional negative, duplicate, fractional, and unsorted lists through
length 100. Floating expected values use the tolerance above; integer expected
values compare exactly. Shared limits apply.

### P053 — `add`

Inputs are signed Python integers, including zero, negative operands, opposite
signs, and integers beyond fixed-width machine ranges. Return the exact sum.
The annotation is respected: arbitrary objects, strings, and float-specific
behavior are not tested. All pairs in `[-12,12]` plus machine-width boundaries,
60-digit integers, and random pairs are covered. Exact numeric comparison and
shared limits apply.

### P055 — `fib`

Inputs are nonnegative integers. Use `F(0)=0`, `F(1)=1`, and
`F(n)=F(n-1)+F(n-2)`. Negative indices are excluded. The supplied `fib(0)` and
`fib(63)` cases establish both the zero convention and the need to avoid naive
exponential recursion. Tests cover 0–32, precision/overflow boundaries, random
indices, and values through 500. Exact integer answers reject rounded floating
formulas when inaccurate. Shared limits apply; no specific algorithm is required.

### P064 — `vowels_count`

Inputs are ASCII alphabetic words, with the empty string additionally required by
the examples. Count each `a/e/i/o/u` without regard to case. Count one additional
`y/Y` only if it is the final character. Interior `y` does not count and preceding
vowels do not affect the rule. Cases include every individual ASCII letter,
vowelless words, repeated `y`, uppercase endings, and long/random words.
Accented-vowel conventions and non-word punctuation are not imposed. Exact
numeric comparison and shared limits apply.

### P075 — `is_multiply_prime`

Inputs are integers strictly below 100, including negative integers, zero, and
one. Return true exactly when the number is the product of three positive primes,
**with repetitions allowed** (`8`, `12`, and `27` qualify). Nonpositive inputs are
false; the supplied `-98` failure makes the sign rule explicit. The oracle forms
the set of triple-prime products, independently of common trial-factorization
submissions. Every integer from -100 through 99 and two larger-magnitude negative
values are tested. Numbers at or above 100 are outside the stated domain.
Boolean/numeric equality and shared limits apply.

### P077 — `iscube`

Inputs are signed integers. Zero, positive cubes, and negative cubes are true;
other integers are false. An integer-only binary search supplies the oracle,
avoiding floating-root rounding errors. Tests include every integer in
`[-150,150]`, cube neighbors on both signs, random roots through `10**9`, and the
two supplied timeout inputs, including `99999999999999999999999999`. Magnitudes
reach slightly above `10**27`. This exercises large-number performance without
unbounded astronomical inputs. Boolean/numeric equality and shared limits apply.

### P095 — `check_dict_case`

Inputs are dictionaries with arbitrary tested values and hashable keys. Empty
dictionaries are false. Every key must be a string, and either every key must
satisfy Python `str.islower()` or every key must satisfy `str.isupper()`. A string
must contain a cased character: `""`, `"5"`, punctuation-only, and uncased-script
keys fail. Digits or punctuation alongside consistently cased letters do not
invalidate a key. Unicode casing follows Python. Mixed key types, mixed casing,
title case, varied values, and pairwise combinations are covered. Boolean/numeric
equality and shared limits apply.

### P107 — `even_odd_palindrome`

Test **every** permitted integer `1 <= n <= 1000`. Include `n` itself and exclude
zero. Decimal palindromes are classified by their numeric parity, not by their
number of digits. Return a tuple `(even_count, odd_count)`; a list is not a tuple.
Each component compares exactly. Shared limits apply; the full domain is small
enough for straightforward enumeration in each call.

### P111 — `histogram`

Inputs contain lowercase ASCII letters separated by spaces, plus the explicitly
allowed empty string. Repeated/surrounding spaces in nonempty inputs are ignored.
Return only the letters whose frequency equals the maximum, including all ties;
the empty string returns `{}`. Do not report less frequent letters or empty
separator tokens. Tests exhaust sequences of lengths 1–5 over three letters and
add broader alphabets and longer runs. Output is an exact dictionary independent
of insertion order; shared limits apply. Multi-letter words, uppercase letters,
and whitespace-only nonempty strings are not required.

### P116 — `sort_array`

Inputs are lists of signed integers, including the empty list. Despite the
“non-negative” prose, negative inputs are explicitly required by the examples.
Sort by `(number of one bits in abs(n), n)`, preserving duplicates. The sign does
not add a one bit and there is no fixed-width two's-complement representation.
Thus `[1,5,2,3,4]` becomes `[1,2,4,3,5]`, and `[-2,-3,-4,-5,-6]` becomes
`[-4,-2,-6,-5,-3]`; the displayed statement outputs are erroneous. Coverage
includes ties, zero, mixed signs, powers of two, 60-bit numbers, exhaustive short
arrays, and random lists. Return a list, compared exactly. Shared limits apply.

### P121 — `solution`

Inputs are nonempty integer lists. Positions are **zero-based**, so inspect
indices 0, 2, 4, etc. Sum only odd-valued elements there, including negative odd
integers. The empty list is excluded by the statement. Exhaustive small arrays,
singletons, all-even arrays, alternating parity, large integers, and random
lists are covered. Exact numeric comparison and shared limits apply.

### P125 — `split_words`

Use the following branch order, consistent with the accepted example program:

1. If a literal ASCII space occurs anywhere, return Python `txt.split()`, which
   collapses runs and strips surrounding whitespace. Commas remain in tokens.
2. Otherwise, if a comma occurs, return `txt.split(',')`, retaining empty fields.
3. Otherwise, return the count of lowercase ASCII letters in `bdfhjlnprtvxz`.

The prose says “whitespace,” but the accepted program tests **literal space** to
choose its branch. This is a deliberate compatibility decision: a tab/newline
without a space does not itself trigger word splitting. If a space is present,
tabs/newlines are split too. The suite checks this distinction, all-space and
empty input, repeated commas, repeated spaces, mixed delimiters, uppercase,
digits, punctuation, and every ASCII letter. Non-ASCII alphabet ordering is
left unspecified and not tested. List results compare exactly, and count results
use exact numeric equality. Shared limits apply.

### P131 — `digits`

Inputs are positive integers. Multiply all odd decimal digits, preserving their
multiplicity; skip all even digits, including zero. Return zero if no odd digit
occurs. Zero as the whole input and negative integers are outside the stated
positive domain. Tests cover all 1–1000, repeated odd digits, internal zeroes,
all-even values, random integers, and numbers up to 80 digits. Exact integer
comparison and shared limits apply.

### P132 — `is_nested`

Inputs are strings containing only `[` and `]`, including the empty string.
Require a **contiguous correctly matched bracket region with nesting depth at
least two**. Unmatched brackets elsewhere do not invalidate that region.
Equivalently, match brackets with a stack and detect a completed pair that
contains a completed pair. Both pairs must actually close: `[[]` is false,
whereas `[[[]]` is true because its suffix contains `[[]]`.

The word “subsequence” cannot mean arbitrary character deletion here: the
reference explicitly rejects that interpretation for `[][][]`, and the examples
also reject adjacent independent pairs. Global balance is not required because
`[[]][[` is explicitly true. No passing sample was supplied, so the contiguous
region interpretation is an inference from these constraints. The suite covers
all 2,047 bracket strings of lengths 0–10, every statement example, unmatched
prefixes/suffixes, deep but incompletely closed strings, and random longer
strings. Boolean/numeric equality and shared limits apply.

### P160 — `do_algebra`

Inputs are a nonempty operator list over `+`, `-`, `*`, `//`, `**`, and a list of
nonnegative integers with exactly one more element. Evaluate the unparenthesized
expression with Python precedence: exponentiation is right associative;
multiplication/floor division and addition/subtraction are left associative.
`0**0` is one. Undefined division-by-zero expressions and malformed lists are
excluded because the required return value is not specified for them.

A precedence parser computes the oracle without executing submitted source.
Coverage includes each operator, all operator pairs, zero/one operands, negative
final results, truncation-sensitive division, `2**3**2 == 512`, large integers,
and random expressions up to seven operators. Generated expressions are filtered
to exponents at most 256 and intermediate values at most 1,024 bits, so correctness
does not demand infeasible power towers. The exact integer result is compared;
shared limits apply.

## Validation

`selftest.py` contains 20 independently written correct programs, 24 deliberate
semantic mutations, and execution/protocol regressions. The P132 correct program
uses a brute-force balanced-substring search, independently checking the stack
oracle across its full suite. Every P160 generated expected answer is also checked
against Python evaluation of a trusted, generated expression.

The 60 supplied examples were run and all verdicts matched: 20 accepted examples
passed and 40 rejected examples failed. Additional tests cover syntax/load/call
errors, absent imports/functions, intentional exits, printed fake verdicts,
ordinary printing and descriptor writes, unsupported/oversized results, hangs,
disabled child timers, legal input mutation, malformed API arguments, and recovery
after failures. Each test also enforces a per-verification elapsed-time bound.
All 68 additional verdict checks passed, including cleanup and recovery checks.
A separate sleeping submission with its child timer disabled was rejected by the
parent wall timeout in 12.003 seconds.

Local validation uses Python 3.10.12, the interpreter available in this workspace;
Python 3.12 is not installed here. The implementation uses standard-library APIs
available in both versions and no third-party dependency. NumPy is also absent
locally, so optional NumPy scalar normalization was not exercised here. The command
below repeats the complete regression run without modifying the supplied data:

```sh
python3 selftest.py /path/to/spec_k3_2
```
