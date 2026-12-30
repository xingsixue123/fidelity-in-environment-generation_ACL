# Grader decisions

`verifier.py` exports `verify(task_id, code) -> "PASS" | "FAIL"` for all 20 supplied
task IDs. It is self-contained and uses only the Python standard library. The task
statements and the 60 graded examples in the supplied directory are the only
external evidence used. No packages were installed and no network access was used.

## General policy

- The prose defines the intended operation. Where the statements conflict with
  their examples or the observed grading behavior, the explicit graded outcomes
  take priority. Specific exceptions are recorded below.
- There are 14,194 deterministic test calls across the 20 tasks, including repeated
  calls. Each task combines examples, boundary cases, small exhaustive domains
  where useful, and random cases from a private, fixed `random.Random` seed.
  Random cases are reproducible and do not change the caller's random state.
- Expected results are computed in the parent before execution. Submitted source
  is compiled and executed **only in a separate `sys.executable` subprocess**.
  Expected results are not passed to that subprocess. The parent validates the
  returned data; a printed `PASS`, an exit code of zero, or incomplete results
  cannot constitute success.
- The source is a complete Python module, with ordinary builtins and a registered
  module name `submitted_program`. Imports, helpers, decorators, extra definitions,
  and printing are allowed. No missing imports are supplied, markdown fences are
  not removed, and source is not repaired. An annotation such as `List[str]`
  without the necessary import fails under normal Python annotation semantics.
- Each submission has a fresh process and temporary working directory. Tests within
  that process share the loaded function, but each call receives fresh arguments.
  Mutation of input lists or dictionaries is allowed; input preservation is not
  specified. Repeated cases check for unintended persistent accumulator state.
- Output comparison follows ordinary Python value equality, with no numeric
  tolerance: integral floats can equal integers, and `0`/`1` can equal booleans.
  Strings must match exactly, including spacing. Lists and tuples remain distinct;
  sequence order and duplicates matter. Dictionaries compare by keys and values,
  ignoring insertion order. Numeric numpy scalars are supported without requiring
  numpy in the grader. Arbitrary objects, generators, arrays, non-finite numbers,
  and structures deeper than 24 levels fail. All expected outputs are finite.
- A typed JSON format preserves tuples and non-string dictionary keys. The parent
  never unpickles or executes candidate-controlled output. Standard output and
  standard error are discarded at the OS file-descriptor level.
- **The same limits apply to every task:** four seconds for loading and for each
  function call (including argument decoding and output encoding), twelve seconds
  for the entire subprocess, ten CPU seconds, 2 GiB virtual memory, 128 open file
  descriptors, 8 MiB result/file size, and 1 MiB source size. BLAS thread counts
  are limited to one. The parent kills the subprocess's process group on timeout
  and after completion, then removes the temporary directory. This catches the
  demonstrated exponential and linear-search timeouts without imposing tight
  timing requirements on normal solutions.
- Syntax errors, missing/noncallable entry points, load/call exceptions, early
  process exits, unsupported output, resource exhaustion, and timeouts return
  `FAIL`. Invalid task IDs, wrong API argument types, and ordinary grader-side
  errors also return `FAIL`; the public entry point catches `BaseException`.
- The subprocess and resource limits contain ordinary faulty model-written code.
  They are not a hardened OS sandbox against intentionally hostile filesystem,
  signal, or harness manipulation. No finite test suite proves correctness on an
  unbounded domain. Resource limits and sampled ranges are practical grading
  choices, not additional mathematical requirements of the functions.

## Per-task interpretations and coverage

All tasks use the general limits and equality rules above. The counts below
include repeated calls. Except for explicitly recorded compatibility cases,
malformed inputs outside the selected domain are not graded.

| ID / function | Valid inputs and expected behavior | Coverage / choices |
| --- | --- | --- |
| P015 `string_sequence` | Nonnegative integers. Return decimal integers `0` through `n`, inclusive, joined with exactly one ASCII space and no leading/trailing space. | 100 calls; exhaustive `0..50`, decimal boundaries and samples through 4096. Negative inputs are excluded because a sequence starting at zero and ending at a negative integer is unspecified. |
| P019 `sort_numbers` | Lowercase numeral words `zero` through `nine`, separated by ASCII spaces. Empty and space-only strings are allowed. Ignore extra separator spaces, preserve repetitions, and return numerals in numeric order with single spaces. | 276 calls; every ordered pair of numeral words, all ten words in reverse order, repeated words, repeated/edge spaces, and random lists up to 150 words. Invalid words, case variants, and non-space separators are excluded. |
| P028 `concatenate` | A possibly empty list of arbitrary strings. Concatenate them in order without adding, deleting, trimming, or reordering characters. | 178 calls; empty components, punctuation, Unicode, combining marks, tabs, newlines, NUL, 3000 components, and long strings. Non-string elements are excluded. |
| P035 `max_element` | Nonempty lists of finite integers or real numbers; return the greatest element. | 201 calls; singletons, all-negative lists, ties, endpoint/interior maxima, quarter-valued floats, arbitrary-precision integers, ascending/descending lists through length 512, and the exact 33-element timeout witness. Empty lists, NaN, infinities, and heterogeneous incomparable objects are excluded. |
| P043 `pairs_sum_to_zero` | Integer lists; two **distinct positions** must sum to zero. Thus `[0]` is false and `[0, 0]` is true. Also accept the empty string as an empty input and return false. | 962 calls; all lists over `-2..2` through length four, random mixed-sign lists, large integers, and long no-pair cases. The empty-string exception is explicitly required by graded submission 1; it is not generalized to arbitrary string inputs. |
| P047 `median` | Nonempty finite numeric lists. Sort numerically, return the center element for odd length, and the arithmetic mean of both center elements for even length. | 220 calls; every length `1..100`, unsorted lists, negatives, duplicates, fractional medians, exact binary fractions, and large integers. The docstring's `15.0` is a typo: `[-10, 4, 6, 1000, 10, 20]` has median **8.0**, as confirmed by the graded example. Empty lists and non-finite values are excluded. |
| P053 `add` | Two signed integers; return their exact sum. | 606 calls; every pair from `-10..10`, zeros, cancellation, signs, and values beyond 32-bit, 64-bit, and floating-point precision, through 100 decimal digits. No wrapping, truncation, or approximate arithmetic. Nonintegers are excluded by the signature. |
| P055 `fib` | Nonnegative integer indices with `F(0)=0`, `F(1)=1`, and the standard recurrence. | 123 calls; all indices `0..100`, the timeout witness 63, and selected indices through 500. Exact large integers reject floating-point formula approximations; large indices reject naive exponential recursion. Negative indices are excluded. |
| P064 `vowels_count` | ASCII-letter words, including the empty word. Count `a/e/i/o/u` case-insensitively and count one additional vowel if the final character is `y` or `Y`. | 279 calls; every ASCII letter, upper/lower case, internal and repeated `y`, words with no ordinary vowels, empty input, random words, and long repeated letters. Spaces, punctuation, and non-ASCII vowel conventions are unspecified and excluded. |
| P075 `is_multiply_prime` | Integers strictly below 100, including zero and negatives. True exactly for the product of three positive primes, counting multiplicity. | 315 calls; exhaustive `-200..99`, `-98` from the rejection, and a much larger negative. Nonpositive inputs are false; `8=2*2*2` and `27=3*3*3` are true. Three distinct primes are not required. Inputs at or above 100 are excluded. |
| P077 `iscube` | Any signed integer; true exactly when it is an integer cube. Zero and negative cubes are valid. | 1611 calls; exhaustive `-512..512`, both timeout witnesses, positive/negative cubes and nearby noncubes, roots beyond `2**53` and through `2**80+123`. The oracle uses integer binary search, with no floating-point tolerance. Large inputs exercise both accuracy and scalability. |
| P095 `check_dict_case` | Dictionaries with arbitrary values and string or non-string keys. The dictionary must be nonempty and every key must be a string satisfying `islower()`, or every key must satisfy `isupper()`. | 250 calls; mixed case, mixed key types, digit-only/empty/punctuation-only keys, cased strings with digits or punctuation, Unicode cased/uncased characters, and irrelevant mixed values. A key must contain a cased character: comparing a key to its lowercased form alone is insufficient, as the `'5'` rejection demonstrates. |
| P107 `even_odd_palindrome` | Integer `n` in `1..1000`. Count decimal palindromes in **1 through n inclusive**, grouped by numerical parity. Return `(even_count, odd_count)` as a tuple. | 1008 calls; the entire stated domain plus repeats. Zero is not counted. The number of digits does not determine parity. The wording `range(1, n)` is resolved by the explicit inclusive wording and examples. |
| P111 `histogram` | Lowercase ASCII letters separated by spaces; empty input and extra separator spaces are allowed. Return a dictionary containing exactly the most frequent letters and their counts, including every tie. | 221 calls; empty/space-only strings, one letter, tied and untied maxima, all letters, repeated spaces, random distributions, and a frequency of 2000. Spaces are separators, not letters. Multi-letter tokens and non-space separators are excluded. |
| P116 `sort_array` | Lists of signed integers, including empty lists. Sort by `(number of set bits in abs(value), signed value)` in ascending order, preserving duplicates. | 577 calls; small exhaustive arrays, random signs, zero, ties, duplicates, and 100-bit values. The negative example establishes that negative integers are valid despite the prose. Both docstring orderings are corrected by graded results: `[1,5,2,3,4]` becomes `[1,2,4,3,5]`, and `[-2,-3,-4,-5,-6]` becomes `[-4,-2,-6,-5,-3]`. Fixed-width two's-complement bit counts are not used. |
| P121 `solution` | Nonempty integer lists. Sum odd-valued elements at zero-based indices `0,2,4,...`. Negative odd integers count normally. | 933 calls; all lists over `-2..2` of lengths one through four, negative values, zeros, arbitrary-precision values, and random longer lists. Empty input is excluded by the statement. |
| P125 `split_words` | If an ASCII space occurs, return `txt.split()`; otherwise, if a comma occurs, return `txt.split(',')`; otherwise count ASCII letters in `bdfhjlnprtvxz`. Empty undelimited input returns zero. | 318 calls; all ASCII letters, digits/punctuation, repeated/edge spaces, whitespace-only strings, comma-only strings, consecutive/edge commas with empty fields preserved, and both separators together. Space splitting takes priority over comma splitting. Mixed whitespace is tested when an ASCII space is also present. The accepted submission checks for a literal space, while the prose says whitespace; **tab/newline-only separator cases are deliberately omitted** so either interpretation is accepted. Non-ASCII text is tested only in split branches; alphabetic-index conventions for non-ASCII letters are omitted. |
| P131 `digits` | Positive integers. Multiply every odd decimal digit, including repetitions, ignoring even digits and zeros; return zero if there are no odd digits. | 1201 calls; every `1..1000`, all-even digits, ones, zeros surrounding odd digits, repeated nines, and integers up to 200 digits. Zero and negative inputs are excluded by the positive-integer precondition. |
| P132 `is_nested` | Strings containing only `[` and `]`, including empty/unbalanced strings. True when an ordinarily matched bracket pair encloses another matched pair. Equivalently, some balanced contiguous region has depth at least two. Unmatched prefix/suffix brackets do not invalidate a nested region. | 2233 calls; all bracket strings through length ten, random strings up to 200, long flat/deep/unmatched cases, and every supplied example. “Subsequence” is **not** interpreted as arbitrary character deletion: the explicit rejection for `[][][]` requires false, even though deleting characters could form `[[]]`. Merely reaching depth two without completing two pairs is insufficient. Global balance is not required (`[[]][[` is true). |
| P160 `do_algebra` | One or more operators from `+`, `-`, `*`, `//`, `**`; one more operand than operators; nonnegative integer operands. Evaluate the unparenthesized expression with Python precedence: exponentiation right-associative, multiplication/floor division next and left-associative, addition/subtraction last and left-associative. | 2582 calls; each single operator with small operands, every two-operator combination with operands `0..3` when defined, mixed chains up to eight operators, zeros, negative final results, `0**0=1`, exact large powers, and nonexact floor divisions. Division by zero and expressions exceeding a 4096-bit intermediate bound are omitted. A shunting-yard oracle computes results without evaluating submitted text. |

## Validation

`test_verifier.py` runs the 60 supplied example submissions, an independently
written correct implementation and a deliberately wrong implementation for every
task, and 23 process/API/return-format regression cases. It also cross-checks the
bracket oracle against an exhaustive balanced-region search, the algebra oracle
against Python evaluation of generated trusted expressions, and the cube oracle
against an enumerated small-domain cube set.

Run with `python3 -B test_verifier.py`. Its optional `--material` argument selects
the supplied directory; the grader itself does not read that directory at runtime.
The local interpreter is Python 3.10.12; the implementation uses APIs available in
the requested Python 3.12 environment. No Python 3.12 executable was assumed or
downloaded.

Observed results: all 60 supplied verdicts matched, all 20 independent correct
implementations passed, and all 20 deliberate mutants failed. The initial 20
harness checks also matched, for 120/120 checks in the main run. Normal
implementations completed in under 0.5 seconds locally; demonstrated hangs were
terminated at approximately 4.1 seconds. All three additional checks also passed:
the parent watchdog stopped a sleeping submission with `SIGALRM` disabled in
12.04 seconds, large printed output was discarded, and the memory limit rejected
an oversized allocation. Total validation: **123/123 verdict checks matched**.
