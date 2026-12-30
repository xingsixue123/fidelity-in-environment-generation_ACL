# Grader decisions

`verify(task_id, code)` accepts the twenty ids in the README and returns only `PASS` or `FAIL`. Submitted source is compiled and run exactly as given in a fresh `sys.executable` subprocess; the grader supplies no imports, strips no Markdown fences, and requires the named function. Exceptions, missing functions, invalid results, and hangs fail. The submission may print, but prints do not count as answers. Each execution of the submitted program and each function call has a 4-second wall-clock limit; the whole subprocess has a 28-second limit. These are the `max(4 s, 4 × reference time)` limits for the selected inputs, whose reference evaluations are below one second each. Cases are deterministic and include boundary, structured, and seeded random inputs.

Results are compared outside the submission process with Python `==` on ordinary values. For a float expected result, an absolute difference at most `1e-6` also passes. Thus equal bool/int and int/float values pass, but a list does not stand in for a tuple. NumPy scalar results and dictionary subclasses such as `Counter` are accepted after conversion to equivalent built-in values. Arbitrary custom equality objects are rejected so submissions cannot force a match through `__eq__`. Very long strings are compared by length and SHA-256 digest. Inputs and expected results are selected by the grader; untrusted code is not executed in the grader process. This is process isolation for grading, not a security sandbox against a deliberately hostile Python program.

| Task | Tested input domain and expected behavior |
| --- | --- |
| P015 `string_sequence` | Nonnegative integers from 0 through 1,000,000; exact space-separated decimal sequence including both endpoints. |
| P019 `sort_numbers` | Empty string and valid number words `zero`–`nine` separated by single spaces; sort by numeric value and retain duplicates. |
| P028 `concatenate` | Lists of strings, including empty lists, empty strings, whitespace, and Unicode; return their exact concatenation. |
| P035 `max_element` | Nonempty numeric lists, including about 230 all-float lists and mixed int/float lists; return the largest element. |
| P043 `pairs_sum_to_zero` | Integer lists, including empty and duplicate-containing lists; two different positions count, so `[0, 0]` is true but `[0]` is false. |
| P047 `median` | Nonempty integer and about 150 float lists; sort numerically and return the middle value or true mean of the two middle values. Result type is immaterial under equality and float tolerance. |
| P053 `add` | Integers, a few bools, and values up to about `10^29`; return the exact sum. No floats are passed. |
| P055 `fib` | Every integer from 0 through 86, plus `False` and `True`; use `F(0)=0`, `F(1)=1`, and exact integer values. The upper bound catches float Binet formulas; the per-case timeout catches naive exponential recursion. |
| P064 `vowels_count` | Empty string and ASCII letter-only words in either case; count `a,e,i,o,u` case-insensitively and final `y`/`Y` once. No non-letters or non-ASCII letters are passed. |
| P075 `is_multiply_prime` | Positive integers from 1 through 99 and about 30 nonpositive inputs down to -102; true exactly when the positive input has three prime factors counted with multiplicity (for example 8, 12, and 30). Zero and negatives are false. |
| P077 `iscube` | Integers with magnitude up to about `10^26`, including roughly 70 negatives; true for exact positive, negative, or zero integer cubes. Large cubes and neighbors catch linear scans and near-miss errors. |
| P095 `check_dict_case` | Dictionaries with string keys only, including empty, mixed case, and keys with digits/symbols. Empty dictionaries are false. All keys must satisfy `islower()` or all must satisfy `isupper()`; keys without cased letters satisfy neither. |
| P107 `even_odd_palindrome` | Positive `n` from 1 through 1,000 inclusive; count decimal palindromes in `1..n` by even/odd value and return `(even_count, odd_count)` as a tuple. |
| P111 `histogram` | Empty string or space-separated lowercase letters with frequent repeated, leading, and trailing spaces; ignore empty tokens and return every letter tied for maximum frequency with its count. |
| P116 `sort_array` | Nonnegative integer lists, including empty and duplicates, plus the statement's one negative example. Sort by `(number of 1-bits in abs(value), signed value)`. This follows the prose and owner clarification over the contradictory examples. |
| P121 `solution` | Nonempty integer lists; sum odd values at zero-based even indices, including negative odd values. |
| P125 `split_words` | Strings with spaces/newlines, comma-separated nonempty pieces, or neither. Whitespace takes priority and uses `str.split()` semantics; otherwise commas split with `str.split(',')`; otherwise count lowercase letters at odd zero-based alphabet positions (`b,d,...,z`). No tab or carriage-return cases are included. |
| P131 `digits` | Positive integers; multiply all odd decimal digits, returning 0 when none occur. |
| P132 `is_nested` | Bracket-only strings from empty through 469 characters, including many over 300. True only if a **contiguous**, balanced substring reaches nesting depth at least two. Adjacent pairs such as `[][][]` are false. |
| P160 `do_algebra` | Two or more nonnegative integer operands with one fewer operator from `+`, `-`, `*`, `//`, `**`. Evaluate the written expression using normal Python arithmetic precedence, right-associative exponentiation, and floor division. Generated cases avoid division by zero and impractically huge exponent results. |

The verifier was checked against a correct implementation for every task, targeted incorrect implementations for the main ambiguities, missing imports, fenced source, prints without a return value, and a nonterminating function. All produced the expected `PASS` or `FAIL` outcomes.
