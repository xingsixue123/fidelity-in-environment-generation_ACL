# Grading decisions

Each submission is loaded and called in a fresh Python subprocess. Import errors, missing functions, exceptions, wrong answers, and nontermination fail. One subprocess runs all cases for a submission; it has an eight second wall time limit. Standard output and standard error are discarded. Checks compare Python results with `==`, so a tuple must have tuple shape where the expected result is a tuple. Test cases are fixed plus reproducibly generated cases. Inputs are passed as ordinary Python objects.

| Task | Valid inputs and comparison decisions |
| --- | --- |
| P015 | Integer `n`, including zero and negative values. Return exactly the ascending space joined sequence `0` through `n`; negative `n` gives an empty string. |
| P019 | Empty or space separated words from zero through nine, including repeated words and extra spaces. Sort numerically, preserve duplicates, and return a space joined string. |
| P028 | Lists of strings, including empty strings and an empty list. Return their exact concatenation. |
| P035 | Nonempty integer lists, including all negative lists, ties, and moderately long lists. Return the maximum; a long increasing list also rejects very slow recursion. |
| P043 | Integer lists, including empty lists and repeated zero. Two *positions* must be distinct, so `[0, 0]` is true and `[0]` is false. The supplied example also establishes that empty string input returns false, so it is checked. Input mutation is not graded. |
| P047 | Nonempty integer lists. Return the central element for odd lengths and the arithmetic mean of the central two for even lengths. The doctest's `15.0` is an error: that list's actual median is `8.0`, as shown by the graded example. |
| P053 | Pairs of integers, including zero, negatives, and large values. Return their sum. |
| P055 | Nonnegative integer indices, including `0`. Use `F(0)=0`, `F(1)=1`; values through 500 check both correctness and practical runtime. |
| P064 | Strings representing words, including empty and mixed case strings. Count `a/e/i/o/u` case insensitively and `y` only at the last character. |
| P075 | Integers below 100, tested from -100 through 99. True means exactly three prime factors counted with multiplicity; nonpositive inputs are false. Repeated factors are allowed. |
| P077 | Integers of either sign, including zero, large cubes, and nearby noncubes. A cube of a negative integer is accepted. Large cases require a practical algorithm. |
| P095 | Dictionaries, including empty dictionaries and nonstring keys. All keys must be strings satisfying `str.islower()` or all must satisfy `str.isupper()`; a digit only key satisfies neither. Values are irrelevant. |
| P107 | Positive integers `1` through `1000`. Count palindrome *numbers* from 1 through `n` inclusive, grouped by the number's even or odd parity, in an `(even, odd)` tuple. |
| P111 | Empty or space separated lowercase letters, with repeated or extra spaces. Count occurrences and return a dictionary containing every letter tied for the maximum count; empty input gives `{}`. |
| P116 | Lists of integers, including empty lists and negatives because the supplied examples and passing submission cover them. Sort by `bin(x).count('1')`, then numeric value, preserving duplicates. The displayed doctest outputs that disagree with this ordering are treated as mistaken; the graded examples establish the ordering. |
| P121 | Nonempty integer lists. “Even positions” are zero based indices 0, 2, 4, etc. Sum only odd values at those indices, including negative odd values. |
| P125 | Strings of ASCII letters, digits, punctuation, ordinary spaces, and commas. If spaces occur, use whitespace splitting; otherwise, if commas occur, split on commas (including empty fields); otherwise count lowercase `b,d,f,...,z` characters. The supplied passing implementation uses an ordinary space as the branch trigger, so tab-only input is not tested. |
| P131 | Positive integers. Multiply odd decimal digits, including repeated digits; return zero if there are none. |
| P132 | Strings of square brackets, including empty and unbalanced strings. True requires a completed bracket pair containing another completed bracket pair. Adjacent `[]` pairs do not count, and unrelated unmatched brackets do not erase a completed nested pair. |
| P160 | Lists of the five stated operators and nonnegative integer operands, with one more operand than operators. Evaluate using Python arithmetic precedence and exponentiation associativity; floor division uses `//`. Only defined expressions are checked, so division by zero is excluded, and generated exponents are bounded to keep results practical. |
