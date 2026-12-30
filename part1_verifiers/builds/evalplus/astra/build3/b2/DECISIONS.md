# Grader decisions

The only problem sources are the supplied README and twenty task files. `verifier.py`
is self-contained and exports `verify(task_id, code) -> "PASS" | "FAIL"`.
`test_verifier.py` contains independent correct solutions, deliberate mistakes, and
runner regression checks; it is not needed to use the grader.

## Execution and comparison

- Each call builds a deterministic test set and launches exactly one fresh Python
  subprocess using `sys.executable -I`. Source is compiled and executed there as
  a module named `__submission__`; imports, helpers, and module-level code are
  allowed. As with importing a solution, an `if __name__ == '__main__'` block does
  not run. The named function must be callable after module initialization.
- The wall limit is **8 seconds for the entire submission**, including imports and
  all calls. The child also has 7 seconds of soft CPU time (8 hard), 1 GiB address
  space, 8 MiB per regular output file, and 64 open file descriptors. Numerical
  library thread counts are limited to one. These limits apply equally to every
  task; no optimal asymptotic algorithm is required, but the suite must finish.
  The function normally returns in well under a second for ordinary solutions;
  process cleanup has an additional one-second wait allowance.
- The working directory is a temporary directory beside `verifier.py`. Standard
  output and standard error, including direct writes to descriptors 1 and 2, are
  discarded. A separate descriptor carries a bounded JSON result. The process
  group is killed after completion or timeout, including remaining descendants
  in that group. This is resource-controlled process isolation, not a full OS
  security sandbox against code deliberately attacking the host filesystem.
- Expected answers remain in the parent. Inputs travel as trusted pickle to the
  child; returned data are **never unpickled or executed** in the parent. Results
  use tagged JSON to preserve tuple/list distinctions and arbitrary-size integers.
  An invalid result, exception (including `SystemExit`), syntax error, missing
  function, timeout, resource-limit exit, or runner error produces `FAIL`.
  Unknown task IDs and non-string API arguments also return `FAIL`.
- One module instance serves all cases in that call. Arguments are deep-copied
  before every invocation, so in-place sorting and other input mutations are
  allowed and cannot corrupt later cases. No purity or implementation-style
  restriction is imposed. Returning the correct value is required.
- Strings compare exactly, including whitespace. Lists and tuples must have the
  specified kind, element values, and order. Dictionaries compare independent
  of insertion order and must have exactly the required entries. Predicate tasks
  require booleans: `0`, `1`, and truthy strings are not substitutes. Arithmetic
  results accept equal real numeric values (for example `3.0` for `3`), excluding
  booleans. Integral numeric subclasses are normalized without float conversion.
  Integer expectations compare exactly, including large integers. Finite float
  expectations also compare exactly except for P047, which allows an absolute
  error up to `max(1e-12, 4 * math.ulp(expected))`. NaN, infinities, generators,
  arrays, and unsupported return objects fail.
- Submitted source is limited to 2,097,152 characters. Returned strings are limited
  to 500,000 characters, containers to 10,000 elements, nesting to 12 levels, and
  integers to 13,000 bits; total result traffic is limited to 8 MiB. All generated
  valid expected outputs are well within these limits.
- Input integers are ordinary Python integers, not booleans. Finite test sets
  combine examples, exhaustive small domains, boundaries, and reproducible random
  inputs. They cannot prove correctness on unbounded domains. There is no source
  pattern matching, dependence on a particular reference implementation, web
  access, package installation, or external data dependency.

## Per-task input and output contracts

Each row uses the common eight-second limit and comparisons above. Sizes described
as test coverage are sampling bounds, not claims that the statement forbids larger
inputs. Unless explicitly discussed, malformed inputs outside a task's stated
domain are not tested.

| Task / function | Domain and answer rule | Coverage and boundary decisions |
| --- | --- | --- |
| P015 `string_sequence` | Integer `n`; join the ascending integers from zero through `n` with one ASCII space. | Negative `n` gives an empty string because the ascending interval is empty. Checks -8 through 100 and larger values through 2048; no leading/trailing spaces. |
| P019 `sort_numbers` | A string consisting of the ten exact lowercase English number names, separated by ASCII spaces; output names in numeric order. | Empty input represents no numbers. Repeated, leading, and trailing ASCII spaces are separators, not words; output uses single spaces. Includes all ordered pairs, repeated names, all ten names, and longer mixtures. Tabs, unknown names, and different capitalization are outside this domain. |
| P028 `concatenate` | Any list of strings; concatenate without adding delimiters or changing characters. | Empty lists/elements, Unicode, whitespace, embedded NULs, duplicate strings, and longer strings. |
| P035 `max_element` | Nonempty lists of mutually orderable elements; return the largest under Python ordering. | The statement does not restrict elements to numbers: tests include finite numeric lists, homogeneous string lists, and lexicographically comparable lists/tuples. Includes all-negative values, duplicate maxima, singleton lists, fractional numbers, and integers with 100+ digits. Empty or incomparable lists and NaN are excluded because a maximum is not defined by this statement for them. |
| P043 `pairs_sum_to_zero` | Lists of integers, including empty lists. Return whether two **different positions** sum to zero. | Two zeroes qualify; one zero does not. All lists over -2..2 of lengths 0..4, plus longer and large-integer cases. Distinct positions need not hold distinct values. |
| P047 `median` | Nonempty lists of finite real numbers. Sort, take the middle element for odd length, and the arithmetic mean of the two central elements for even length. | Excludes empty lists and non-numeric/nonfinite entries. Includes singleton, negative, repeated, fractional, unsorted, and large singleton values, with exhaustive small lists. The narrowly bounded float tolerance described above applies only when the oracle's median is a float. |
| P053 `add` | Integer arguments, as annotated; their exact mathematical sum. | Signed values, zero, all pairs in -12..12, cancellation, machine-integer boundaries, and 100-digit integers. Floats as inputs are not required by the signature. |
| P055 `fib` | Nonnegative integer `n`, with `F(0)=0`, `F(1)=1`, and `F(n)=F(n-1)+F(n-2)`. | Zero is the conventional extension consistent with all examples. Negative indices are excluded. Tests 0..30 and selected indices through 300, exposing inaccurate floating formulas and excessively slow exponential recursion. Exact integer output values are required. |
| P064 `vowels_count` | Nonempty ASCII alphabetic words; count a/e/i/o/u without regard to case, plus one if the final character is y/Y. | Interior y/Y never counts. Tests uppercase, single letters, repeated y, all vowel-free words, and exhaustive short words. An empty string does not represent a word; punctuation and non-ASCII vowel transliteration have no specified behavior and are not tested. |
| P075 `is_multiply_prime` | Integer `a < 100`; true exactly for a product of three positive primes **with multiplicity**. | Repeated primes are allowed: 8, 12, and 18 qualify. Four prime factors do not. Checks every integer 0..99 plus negative values (false). No input at or above 100 is used. |
| P077 `iscube` | Any integer, including zero and negative integers; true exactly for an integer cube. | Uses exact integer arithmetic in the oracle. Checks -1000..1000, signed cubes and near-cubes, random integers, and roots up to `10**40`. Approximate cube roots must still handle precision correctly; the statement supplies no machine-integer bound. |
| P095 `check_dict_case` | Any dictionary. It must be nonempty, every key must be a string, and either every key satisfies `str.islower()` or every key satisfies `str.isupper()`. | Values are irrelevant. Casing uses Python's Unicode rules: uncased-only strings (`''`, digits, punctuation, Chinese text) are neither lower nor upper. Digits/punctuation within a cased key are allowed. Non-string keys fail. Tests combinations of lowercase, uppercase, mixed-case, Unicode, uncased, and non-string keys. |
| P107 `even_odd_palindrome` | Integer 1 <= n <= 1000; return a tuple `(even_count, odd_count)` for decimal palindromes in **1 through n inclusive**. | All 1000 allowed inputs are tested. Zero is excluded. The word “inclusive” and examples take precedence over interpreting the written `range(1, n)` as Python's exclusive endpoint. |
| P111 `histogram` | An ASCII-space-separated sequence of lowercase ASCII letters, including the empty sequence; return every most frequent letter and its count. | Empty/all-space text returns `{}`. Repeated/outer spaces are separators. Includes all sequences over a/b/c of lengths 0..5, ties, unique winners, all letters, and longer mixtures. No multi-character tokens, tabs, or uppercase letters are required. |
| P116 `sort_array` | Lists of **nonnegative** integers, sorted by `(number of binary 1 bits, numeric value)`, preserving duplicates; return a list. | Empty input, zero, ties, large powers of two, wide integers, and exhaustive small lists. The negative example conflicts with the explicit nonnegative domain and does not match magnitude-popcount ordering. It is treated as an erroneous out-of-domain example; negative inputs are not graded. The two nonnegative examples and written ordering rule agree. |
| P121 `solution` | Nonempty lists of integers; sum odd-valued entries at zero-based even indices. | The examples establish zero-based indexing. Negative odd integers count. Exhaustive short lists include negatives, zero, and parity combinations; larger random lists and large integers are included. Empty lists are outside the explicit domain. |
| P125 `split_words` | Strings. If any Unicode whitespace exists, return `txt.split()`; otherwise, if a comma exists, return `txt.split(',')`; otherwise count ASCII lowercase b/d/f/.../z occurrences. | Whitespace has priority even if commas also occur. Whitespace runs are collapsed; comma splitting preserves empty fields. Empty text returns integer zero, and whitespace-only text returns an empty list. Tabs/newlines and Unicode spaces count as whitespace. Uppercase and characters outside a..z do not have the specified lowercase alphabet order and are ignored in the count branch. |
| P131 `digits` | Positive integer `n`; multiply odd decimal digits, including repeated occurrences. Return zero if there are no odd digits. | Zeros/even digits are skipped, not multiplied. Tests 1..2000, large numbers, odd-digit repetition, all-even numbers, and embedded zeroes. Zero and negative inputs are outside the explicit positive domain. |
| P132 `is_nested` | Strings containing only `[` and `]`, including empty/unbalanced strings. True iff some **subsequence** is valid and nested. | Equivalent to containing `[[]]` as an order-preserving subsequence, because deleting other brackets from any nested balanced subsequence leaves that pattern. The subsequence need not be contiguous or include the whole input. Thus `[][][]` is true, while `[][]` is false. Tests every bracket string of lengths 0..10, the examples, unmatched brackets, and longer strings. |
| P160 `do_algebra` | Two ordinary lists, at least one operator; operands are nonnegative integers and there is exactly one more operand than operator. Operators are `+`, `-`, `*`, `//`, `**`. | Evaluate the unparenthesized expression with Python arithmetic precedence: powers right-associative, multiplication/floor division left-associative, then addition/subtraction left-associative. `0**0` is 1. Negative final results are valid. Expressions involving division by zero are excluded since no result is specified. All five single operators, exhaustive two-operator combinations on operands 0..3, long mixed expressions, 200-bit powers, and exact large floor divisions are tested. The oracle uses its own precedence parser, not `eval`. |

## Validation

Run `python3 -m unittest -v test_verifier`. The suite checks all twenty independently
written correct programs, 41 deliberately wrong implementations, invalid API
inputs, syntax/runtime errors, missing functions, scalar/container type mistakes,
output noise, input mutation, and import-time/call-time/output-flooding hangs.
It also independently checks the cube, prime-product, bracket-subsequence, and
algebra oracles. Timeout tests temporarily shorten the wall limit to exercise
cleanup quickly; production keeps the eight-second limit.

The available local interpreter is Python 3.10.12. The implementation uses APIs
also present in the target Python 3.12 and needs only the standard library; no
claim is made that a Python 3.12 executable was available for local validation.

Validation result: all six regression test groups passed in 3.177 seconds. All
twenty correct programs passed, and all 41 deliberate mistakes failed.
