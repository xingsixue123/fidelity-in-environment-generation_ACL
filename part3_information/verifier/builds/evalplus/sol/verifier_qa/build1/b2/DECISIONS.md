# Grader decisions

The submission is run as written in a separate Python process. There is no import insertion, code-fence removal, or other preprocessing. A missing function, syntax or runtime error, and timeout fail. Each call has a 4-second wall-clock limit; the complete worker has a 27-second limit. The worker discards incidental stdout and stderr. It transports ordinary Python values to the parent before comparison, so a custom `__eq__` cannot make an incorrect result pass. Equal values pass under Python `==`, irrespective of type (for example, `1 == True`); expected floats also accept absolute error at most `1e-6`. Lists and tuples retain their distinct types. Numpy scalar values are converted to their Python scalar equivalents. All cases are deterministic.

| ID | Inputs and expected behavior |
| --- | --- |
| P015 `string_sequence` | Nonnegative integer `n`, from 0 through 1,000,000. Return exactly the numbers 0 through `n`, separated by one space. |
| P019 `sort_numbers` | Empty string and single-space-separated words `zero` through `nine`, including repeats. Sort numerically, retaining every word; empty input returns `''`. |
| P028 `concatenate` | Lists of strings, including empty lists, empty strings, whitespace, and Unicode. Return their exact concatenation. |
| P035 `max_element` | Nonempty numeric lists, including integers, all-float lists, and mixed int/float lists. Return a value equal to the maximum. |
| P043 `pairs_sum_to_zero` | Integer lists, including empty lists and repeated values. Two distinct positions are required; two zeros form a pair, one zero alone does not. |
| P047 `median` | Nonempty integer and float lists of odd and even lengths. Sort numerically and average the two middle values for even lengths. Expected float results use the stated tolerance. |
| P053 `add` | Integers, a few bools, and integers up to about `10**29`; sums must be exact. No float arguments. |
| P055 `fib` | Inputs 0 through 86, plus `False` and `True`. Use `F(0)=0`, `F(1)=1`, and exact integer results. |
| P064 `vowels_count` | Empty string or ASCII letter words. Count `a,e,i,o,u` in either case, plus `y` or `Y` only in the final position. |
| P075 `is_multiply_prime` | Integers from -102 through 99. Return true exactly when the positive number has three prime factors counted with multiplicity; zero and negatives return false. |
| P077 `iscube` | Integers, including negative values, up to approximately `10**26` in magnitude. Return true exactly for integer cubes, including zero and negative cubes. |
| P095 `check_dict_case` | Empty or string-keyed dictionaries. Empty returns false. All keys must satisfy Python `str.islower()` or all must satisfy `str.isupper()`; keys with no cased letters satisfy neither. Nonletters in otherwise cased keys do not change their classification. |
| P107 `even_odd_palindrome` | Positive `n` from 1 through 1000. Count even and odd decimal palindromes in the inclusive range 1 through `n`, returning `(even_count, odd_count)` as a tuple. |
| P111 `histogram` | Empty string or space-separated lowercase letters, often with repeated, leading, or trailing spaces. Ignore empty tokens and return every letter tied for maximum frequency with its count. Empty input returns `{}`. |
| P116 `sort_array` | Nonnegative integer arrays, including empty arrays and duplicates, plus the statement's negative example. Sort by the bit count of the absolute value, then by signed numeric value. The stated rule governs the contradictory examples. |
| P121 `solution` | Nonempty integer lists. Sum odd values at zero-based even indices, including negative odd values. |
| P125 `split_words` | If any whitespace is present, use Python `str.split()` semantics, including repeated spaces and newlines. Otherwise, if commas are present, split on commas; comma cases have no empty pieces. Otherwise count lowercase letters whose zero-based alphabet index is odd. |
| P131 `digits` | Positive integers, including large values. Multiply all odd decimal digits with repetition, or return zero if none exist. |
| P132 `is_nested` | Bracket strings up to 469 characters. Return true iff some **contiguous** balanced substring reaches nesting depth at least two. Noncontiguous subsequences do not count. |
| P160 `do_algebra` | At least two nonnegative integer operands and one fewer valid operators from `+`, `-`, `*`, `//`, and `**`. Cases have defined, manageable integer results. Evaluate with Python operator precedence and associativity, including floor division and right-associative exponentiation. |
