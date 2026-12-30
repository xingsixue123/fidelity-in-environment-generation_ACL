# Grading decisions

All submissions run in a fresh isolated Python subprocess (`sys.executable -I`) with an 8-second wall-clock timeout per `verify` call. A syntax error, missing function, exception, nontermination, abnormal exit, or wrong result is `FAIL`. Incidental printing is ignored. Tests are deterministic, combine boundary examples with seeded generated inputs, and compare exact values. Numeric results may be `int` or `float` if equal to the expected number, but `bool` does not count as a number. Boolean, string, list, dictionary, and tuple results must have their stated types. Inputs are within the domains below; behavior outside those domains is not graded.

| Task | Valid inputs tested | Expected result and comparison |
| --- | --- | --- |
| P015 `string_sequence` | Nonnegative integer `n`, including zero and values across digit boundaries. | Decimal integers `0` through `n`, joined by one ASCII space; exact string. |
| P019 `sort_numbers` | Strings of zero or more valid English number words, with spaces or tabs between words; repetitions allowed. | Words in numeric ascending order, joined by one space; exact string. |
| P028 `concatenate` | Lists of strings, including empty strings and Unicode. | Concatenation in original order; exact string. |
| P035 `max_element` | Nonempty lists of numbers (integers and some finite floats), including negative and repeated values. | Largest element; numeric equality. |
| P043 `pairs_sum_to_zero` | Lists of integers, including empty lists and zero. | `True` iff two *different positions* sum to zero; exact boolean. One zero alone is insufficient. |
| P047 `median` | Nonempty lists of numbers (integers and some finite floats), odd and even lengths. | Middle sorted value or arithmetic mean of the two middle values; numeric equality. |
| P053 `add` | Signed integers, including zero and large magnitudes. | Arithmetic sum; numeric equality. |
| P055 `fib` | Integers `n >= 0`, through 150. | Standard Fibonacci values with `F(0)=0`, `F(1)=1`; numeric equality. |
| P064 `vowels_count` | ASCII letter words, mixed case, plus the empty string. | Case-insensitive `a/e/i/o/u` count, plus `y` only in the final position; numeric equality. |
| P075 `is_multiply_prime` | Integers `0 <= a < 100`. | Exactly three prime factors *with multiplicity* (so `8=2·2·2` is true); exact boolean. |
| P077 `iscube` | Signed integers between −1000 and 1000, including zero. | True for an integer cube, including negative cubes; exact boolean. |
| P095 `check_dict_case` | Empty dictionaries, string-key dictionaries, and mixed/non-string-key dictionaries. Values are irrelevant. | True only when nonempty and every key is a string with all keys satisfying `str.islower()` or all satisfying `str.isupper()`; exact boolean. A key with no cased characters does not establish either case. |
| P107 `even_odd_palindrome` | `1 <= n <= 1000`, including range boundaries. | Counts of decimal palindromes among `1..n` inclusive, even count first; exact two-integer tuple. |
| P111 `histogram` | Empty string or strings of space-separated lowercase letters, including repeated spaces. | Dictionary containing every letter tied for maximum frequency and its count; exact dictionary. |
| P116 `sort_array` | Lists of nonnegative integers, including empty lists, zero, ties, and duplicates. | List sorted by `(number of 1 bits, numeric value)`; exact list. The statement explicitly limits inputs to nonnegative integers, although one illustrative negative-number line conflicts with that domain and with the supplied reference implementation; negative inputs are omitted. |
| P121 `solution` | Nonempty lists of signed integers. | Sum of odd values at zero-based even indices `0, 2, ...`; numeric equality. |
| P125 `split_words` | ASCII text, including empty text, whitespace, and commas. | If any whitespace appears, `str.split()` words take priority. Otherwise, if any comma appears, split on commas, preserving empty fields. Otherwise count lowercase ASCII letters at odd zero-based alphabet indices (`b,d,...,z`). Compare exact list or integer as appropriate. |
| P131 `digits` | Positive integers, including values with no odd digits and internal zeroes. | Product of odd decimal digits, or zero if there are none; numeric equality. |
| P132 `is_nested` | Square-bracket strings, including empty and unbalanced strings. Generated cases are limited to those where literal subsequence and complete balanced-span readings agree. | True when there is a valid balanced bracket span containing a nested pair; exact boolean. This avoids grading the statement's ambiguous use of “subsequence” on strings where it changes the answer. |
| P160 `do_algebra` | At least two nonnegative integer operands and one fewer operators from `+`, `-`, `*`, `//`, `**`. Cases exclude division by zero and expressions with enormous results. | Python arithmetic expression value using ordinary precedence, right-associative exponentiation, and floor division; numeric equality. |
