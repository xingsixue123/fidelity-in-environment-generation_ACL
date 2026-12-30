# Grader decisions

`verify(task_id, code)` starts a fresh isolated Python subprocess, loads the submitted program exactly as written, then calls the named function on fixed and deterministically generated cases. A missing function, load or call exception, wrong result, abnormal exit, or seven-second total timeout fails. Submission stdout and stderr are discarded. Lists and dictionaries are compared by value and required to have the stated container type; Boolean answers must be Boolean. Numeric answers use Python equality, allowing an integer result equal to a floating median. Inputs are copied before each call so mutation cannot corrupt later cases. A call normally finishes well before the timeout.

| Task | Valid inputs, oracle, and important cases |
| --- | --- |
| P015 | Nonnegative integer `n`; exact ascending string from `0` through `n`, with one space between numbers. Includes zero and multi-digit bounds. |
| P019 | Space-delimited words from zero through nine, including empty input and duplicates. Sort by numerical rank and retain every occurrence. |
| P028 | Lists of strings, including empty strings, Unicode, and an empty list. Concatenate in original order. |
| P035 | Nonempty integer lists. Use their maximum; includes all-negative, duplicate, ascending 33-element, and descending lists. The longer case detects prohibitively slow recursion. |
| P043 | Lists of integers, plus the empty string shown as a valid reference test. Distinct means distinct positions, so `[0, 0]` is true. Empty and singleton inputs are false. |
| P047 | Nonempty integer lists. Sort first, then return the middle element or mean of the two middle elements. The supplied doctest's `15.0` is inconsistent with its input; the graded example establishes `8.0`. |
| P053 | Integer pairs, including zero, negatives, and large values. Return their sum. |
| P055 | Nonnegative integer indices, including zero and 63. The sequence starts `0, 1`; larger indices expose exponential recursive implementations. |
| P064 | Strings, including empty. Count `a,e,i,o,u` without regard to case, plus a final `y` or `Y`. Internal `y` does not count. |
| P075 | Integers less than 100, including negative numbers and zero. True exactly when a positive integer has three prime factors counted with multiplicity, such as 8 or 30. All integers from -100 through 99 are tested. |
| P077 | Integers including negatives, zero, and very large magnitudes. True for exact integer cubes, with an integer binary-search oracle. Large cases detect linear scans. |
| P095 | Dictionaries, including empty, non-string, digit-only, and mixed-case keys. Every key must be a string with at least one cased character, and all keys must be lowercase or all uppercase, matching `str.islower`/`str.isupper`. Values do not matter. |
| P107 | Integers 1 through 1000. Count palindromic **numbers** from 1 through `n` inclusive by even or odd numeric value, not digit count. |
| P111 | Empty or space-separated lowercase letters. Count each letter and return only those tied for maximum count. Runs of spaces are ignored. |
| P116 | Integer lists, including negatives, duplicates, zero, and empty input. Sort by `(bin(x).count('1'), x)`. This follows the graded negative-number result and corrects the inconsistent displayed equality in the task docstring. |
| P121 | Nonempty integer lists. Sum odd values at zero-based even indices, including negative odd values. |
| P125 | ASCII text cases. If a space occurs, split on whitespace, collapsing runs; otherwise split on commas if present; otherwise count lowercase ASCII letters with odd zero-based alphabet indices. The supplied passing implementation checks for spaces, so tests avoid strings with only tabs or newlines. |
| P131 | Positive integers. Multiply all odd decimal digits, or return zero if none are odd. |
| P132 | Strings containing square brackets. True when there is a balanced bracket substring with a balanced child pair. Unmatched brackets elsewhere are allowed; adjacent `[]` pairs alone do not suffice. Exhaustive strings through length eight are tested. |
| P160 | Operators from `+`, `-`, `*`, `//`, `**`, with one more nonnegative integer operand than operators. Evaluate the resulting Python expression using normal precedence, floor division, and right-associative exponentiation. Cases that would divide by zero are excluded. Generated exponents are kept small enough for ordinary integer evaluation. |

The supplied 60 example submissions were run through this verifier; all verdicts matched their recorded PASS/FAIL labels.
