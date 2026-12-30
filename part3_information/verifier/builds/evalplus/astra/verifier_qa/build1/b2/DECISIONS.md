# Grader decisions

The only task sources are the supplied `spec_2/README.md`, its twenty task
statements, and the owner's answers in the request. The owner's answers take
precedence over conflicting examples or prose. No external solutions, datasets,
downloads, or packages were used.

## Interface and execution

`verifier.py` exports `verify(task_id, code)`, returning only `"PASS"` or
`"FAIL"`. It is self-contained and needs no data files or third-party imports.
Unknown task IDs, non-string arguments, syntax errors, missing/non-callable
functions, import errors, exceptions, premature exit, malformed results, and
timeouts fail. Exceptions during verification or cleanup are contained.

Every call starts a fresh `sys.executable` subprocess with `-I -B`. Submitted
source is compiled and executed verbatim in a fresh namespace with
`__name__ == '__main__'`; there is no fence stripping, annotation rewriting,
import insertion, or function extraction. Helpers and imports are allowed.
In particular, an unresolved `List` annotation fails when Python evaluates it.
The function is reused for all inputs within that verification call, so cached
solutions are supported. Each input is reconstructed from JSON; mutation of an
input is allowed and cannot change the oracle or later input objects.

Execution, imports, and calls happen only in the child. The parent generates
expected results independently and compares returned data. The child receives
one input at a time and never receives expected results. Prints on stdout or
stderr are discarded. A separate length-framed socket carries results, so
printing `PASS` or JSON does not influence the verdict. Returned tuples and
lists have different wire tags. No untrusted pickle is loaded.

## Equality and limits

- Ordinary outputs use Python `==`, without exact return-type requirements.
  For example, integer booleans, integral floats, equal `Counter` dictionaries,
  and numpy integer scalars pass. Lists do not equal tuples. List ordering and
  duplicate multiplicity matter; dictionary insertion order does not.
- If the expected result is a float, equality **or** absolute error at most
  `1e-6` passes. There is no relative tolerance and no tolerance for expected
  integers, strings, or container elements. Test floats are finite; NaN and
  infinity cannot equal them or satisfy the tolerance.
- Results are transported as safe builtin values. Builtin container subclasses
  are normalized, including `Counter`, `defaultdict`, and named tuples. Standard
  `Decimal`, `Fraction`, complex values, and numpy numeric/string scalars are
  also supported. Numpy is imported only by submissions that need it. Arbitrary
  custom objects, executable equality methods, arrays with ambiguous truth
  values, cyclic structures, and unsupported object types fail. This is the
  chosen protection against objects that claim to equal every answer; it is
  not an exact reproduction of arbitrary user-defined `__eq__` behavior.
- Startup and each input exchange have a parent-enforced **4-second** wall
  deadline, including result serialization. All reference computations are
  comfortably below one second per input, so this implements the owner's
  practical `max(4 seconds, 4 × reference time)` limit.
- A **28-second** total deadline, measured from entry into `verify`, leaves
  cleanup time within the requested roughly 30-second bound. A submission can
  therefore fail the total deadline even when each individual call takes less
  than four seconds. The suite exits on the first failure.
- The Linux child has limits of 1 GiB address space, 26 CPU seconds, 64 open
  descriptors, and 1 MiB per created file; core dumps are disabled. Numerical
  library thread counts are limited to one. Protocol frames are capped at
  16 MiB, and returned structures at depth 100 and 200,000 encoded nodes.
  These limits accommodate all selected correct outputs, including the
  roughly 6.9 MB million-number string. Oversized source/results fail.
- The child uses a temporary working directory next to `verifier.py`. Its
  original process group is killed and reaped on both success and failure,
  sockets are closed, and temporary files are removed.

This is isolation for model-written submissions, **not an OS security sandbox**
for determined hostile Python. It does not promise filesystem secrecy, block
all network/system calls, or prevent a hostile child from escaping its process
group or inspecting its harness. Strong hostile-code containment would require
an external sandbox. Ordinary hangs, prints, exits, erroneous results, and
equality tricks are covered without executing submission objects in the parent.

## Per-task domains and coverage

All generation uses private, fixed seeds. The 7,619 cases include statement
examples where consistent with the owner, targeted counterexamples, exhaustive
small domains, and deterministic generated cases. A finite suite cannot prove
correctness on every possible input. Unspecified domains use the conservative
choices below; no excluded owner domain is deliberately tested.

| Task / function | Cases | Domain, expected behavior, and important coverage |
| --- | ---: | --- |
| P015 `string_sequence` | 38 | Nonnegative integers from 0 through 1,000,000. Decimal integers `0` through `n` inclusive, separated by exactly one space, with no surrounding space. Includes zero, digit-length boundaries, and the million-element output. No negative inputs. |
| P019 `sort_numbers` | 116 | The ten lowercase English number words, single-space separators, no surrounding spaces, plus the empty string. Numeric order, preserving every repetition. Includes all ten words separately, reverse order, duplicates, and generated sequences. |
| P028 `concatenate` | 109 | Lists of strings, including empty lists/elements, whitespace, Unicode, combining characters, and embedded NUL. Concatenate exactly, preserving order and characters; introduce no separators. Includes repeated elements and larger strings/lists. |
| P035 `max_element` | 369 | Nonempty numeric lists: integer lists, 230 generated all-float lists plus explicit float examples, and mixed numeric lists. Return the maximum under ordinary numeric comparison, with the global float tolerance. Includes all-negative lists, duplicates, singleton lists, and sorted/reversed lists. No strings, empty lists, NaN, or infinities. |
| P043 `pairs_sum_to_zero` | 894 | Integer lists, including empty/singleton lists. Two **different positions** must sum to zero: `[0,0]` is true; a lone zero is not its own partner. Includes every list of length 0–4 over `[-2,-1,0,1,2]`, separated opposite pairs, duplicates, large integers, and generated positive-only and paired inputs. |
| P047 `median` | 289 | Nonempty integer, float, and mixed lists. Sort numerically; choose the middle element for odd length and the true arithmetic mean of the two middle elements for even length. Includes 150 generated all-float lists, negative/half-integral medians, duplicates, and both length parities. Integral floats/ints may compare equal; float expectations use absolute tolerance. |
| P053 `add` | 291 | Integer arguments, a few booleans, and magnitudes through `10**29`. Exact mathematical sum; `add(True, True) == 2`. Includes cancellation, both signs, zeros, small exhaustive pairs, and integers beyond 64 bits. No floating inputs or rounding tolerance. |
| P055 `fib` | 100 | Every integer from 0 to 86, plus `False`, `True`, and repeated/out-of-order calls. Exact results with `F(0)=0`, `F(1)=1`; `F(86)=420196140727489673`. Large cases reject float Binet approximations and exponential recursion. Numeric equality remains applicable when a float really represents the expected integer exactly. |
| P064 `vowels_count` | 248 | Empty string or ASCII letters only. Count `a,e,i,o,u` without case sensitivity and count exactly the final `y`/`Y` as an additional vowel. Includes all individual ASCII letters, interior/repeated y, mixed case, and many terminal y/Y strings. No spaces, punctuation, or accented letters. |
| P075 `is_multiply_prime` | 217 | Integers from -102 through 99, exhaustively covered. Exactly three prime factors **with multiplicity**. All nonpositive values and 1 are false; 8, 12, 18, 20, 45, 98, and 99 are true. No input at or above 100. |
| P077 `iscube` | 492 | Integers with absolute value below `10**26`, including 70 negative inputs. True exactly for integer cubes, including zero and negative cubes. An integer binary-search oracle avoids float error. Includes large cubes and both immediate neighbors. Rounded floating cube roots are allowed and pass; linear root searches time out. No artificial values above the owner's bound. |
| P095 `check_dict_case` | 313 | Dictionaries with string keys; values do not matter. A nonempty dictionary passes only if all keys satisfy `str.islower()` or all satisfy `str.isupper()`. Digit-only, empty, and symbol-only keys invalidate the dictionary. Digits/underscores/symbols accompanying appropriately cased letters are allowed. Empty/mixed-case dictionaries fail. Despite the statement's mixed-key example, non-string keys are excluded per the owner. |
| P107 `even_odd_palindrome` | 1,012 | Every integer from 1 to 1,000. Count decimal palindromes in **1 through n inclusive**, classifying by the number's numeric parity. Return `(even_count, odd_count)`; zero is excluded. Lists fail because they do not equal tuples. Includes boundaries around one-, two-, and three-digit palindromes. |
| P111 `histogram` | 191 | Space-separated lowercase ASCII letters, often with repeated/leading/trailing spaces, plus the empty string. Ignore empty tokens, count letters, and return all and only maximal-frequency letters with their counts. Empty string gives `{}`. Includes ties, a unique winner, and many irregular spaces. No space-only input. |
| P116 `sort_array` | 169 | Nonnegative integer lists, including empty lists, duplicates and binary boundaries, plus **only** the negative input `[-2,-3,-4,-5,-6]`. Order by `(popcount(abs(value)), signed value)`, retaining duplicates. `[1,5,2,3,4]` gives `[1,2,4,3,5]`; `[1,0,2,3,4]` gives `[0,1,2,4,3]`; the negative example gives `[-4,-2,-6,-5,-3]`. The contradictory ascending examples are not used as oracles. |
| P121 `solution` | 889 | Nonempty integer lists, including zero and negative integers. Sum odd-valued elements at **zero-based even indexes**. Negative odd values contribute with their sign. Includes every list of length 1–4 over a small signed alphabet and generated longer lists. |
| P125 `split_words` | 200 | Whitespace takes precedence over commas; use no-argument `str.split()` semantics, collapsing runs and trimming ends. Tested whitespace is spaces/newlines, never tabs/carriage returns. Otherwise split on commas; tested comma-only inputs have no empty pieces. With neither separator, count occurrences of lowercase ASCII letters with odd zero-based alphabet index (`b,d,...,z`); ignore uppercase and other characters. Empty input gives 0. Includes mixed commas/whitespace and newline-only separators. |
| P131 `digits` | 465 | Positive decimal integers, including 1–300 exhaustively and values with up to 25 digits. Multiply all occurrences of odd digits; return zero if there are none. Zero digits do not annul a product of odd digits. Includes repeated odd digits, even-only numbers, and a large product of repeated nines. Zero/negative inputs are excluded by the statement. |
| P132 `is_nested` | 665 | Bracket-only strings, including empty and malformed strings, of length at most 469. True iff **some contiguous substring** is balanced with maximum nesting depth at least two. Surrounding unmatched brackets are allowed. Includes exhaustive lengths 0–8 except the owner's explicitly untested `'[][]]'`, many 301–469-character inputs, and long negative cases. `'[][][]'` and `'[[][]['` are false. A straightforward quadratic contiguous scan is the oracle. |
| P160 `do_algebra` | 552 | Nonnegative integer operands; at least one operator; exactly one more operand than operators. Operators are `+`, `-`, `*`, `//`, `**`. Interpret the constructed expression using Python precedence: powers associate right; multiplication/floor division and addition/subtraction associate left within their precedence levels. Floor division must not become true division. `0**0` is 1. Only defined, manageable expressions are generated: no division by zero, exponent results bounded during generation, and intermediate/result magnitudes at most `10**18`. Includes every valid one-operation pair over operands 0–6 and many mixed expressions. |

## Validation

`test_verifier.py` is an optional, independently authored regression suite; it
is not imported by `verifier.py`. Run `python3 -m unittest -v test_verifier`.

The suite accepts independent correct implementations for all twenty tasks
(including input mutation, fast-doubling Fibonacci, rounded float cube roots,
and a linear stack-based nesting test), and rejects 43 targeted wrong variants.
It checks numeric equality, float tolerance boundaries, Counter results,
list-versus-tuple behavior, exact source execution, errors/exits, noisy output,
custom equality, cyclic/oversized results, import/call hangs, naive Fibonacci,
linear cube searches, subsequence enumeration, and the overall deadline.
Domain assertions ensure the owner exclusions and maximum sizes are respected.
Independent exhaustive small checks cross-check the cube/nesting oracles, and
every generated algebra oracle result is checked against Python evaluation.

Local validation uses the available Python 3.10.12. The implementation uses
standard-library interfaces supported by the specified Python 3.12 target.
Numpy is not installed locally, so the explicit numpy scalar integration test
is skipped; no package was installed. Builtin, standard-library numeric, and
Counter equality paths were exercised. Correct reference submissions normally
took about 0.01–0.42 seconds per task in this environment, including oracle
generation and process startup.
