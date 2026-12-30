# Grader decisions

## Execution and comparison

- Each `verify` call writes the submission and a small runner to a fresh temporary directory and runs the runner with
  `sys.executable` in a new process group. The submission is never imported into the grader process.
- The runner has a 6-second wall-clock limit. On timeout the whole process group is killed and the result is `FAIL`.
  Exceptions, syntax errors, missing/non-callable functions, process exits, and missing result output also produce
  `FAIL`.
- Submitted stdout/stderr are discarded and stdin is `/dev/null`. Each test call gets a deep copy of its arguments.
- A task passes only when every case passes. Boolean tasks require an actual Python `bool`. String/list/tuple/dict
  tasks require the corresponding built-in container type. Integer results accept integral numeric types but not
  `bool`; median results accept real numbers. Floating-point tolerance is not used because all expected numeric
  results in this batch are exact integers or exact halves.
- Tests are deterministic. Edge cases include empty containers/strings where the statement permits them, duplicates,
  negatives where permitted, and boundary values.

## Per-task domains and oracles

- **P015** `n` is a non-negative integer. Expected output is `' '.join(map(str, range(n + 1)))`; tested for
  `0, 1, 2, 3, 5, 10, 25, 100`.
- **P019** Input contains words from `zero` through `nine` separated by whitespace. Sorting is by numeric value, not
  lexicographically. Empty input, repeated words, all ten words, and multiple spaces are tested.
- **P028** Input is a list of strings; expected result is their direct concatenation with no separator. Empty lists,
  empty strings, and mixed strings are tested.
- **P035** The list is non-empty (otherwise a maximum is undefined); only integer elements are tested. Empty lists are
  deliberately not required.
- **P043** Indices must be distinct, so `[0, 0]` is `True`. A set-based oracle checks for a prior `-value`.
- **P047** The list is non-empty; empty input is undefined and is not tested. Odd-length results are the middle value;
  even-length results are the exact average of the two middle values. Results are compared numerically.
- **P053** Inputs are integers, including zero and negatives; output must be their sum.
- **P055** `n` is a non-negative integer, with `fib(0) = 0`. Values through 25 are tested, avoiding an unreasonable
  performance penalty for otherwise correct exponential implementations.
- **P064** Vowels are `a,e,i,o,u` (case-insensitive). `y`/`Y` counts only when it is the final character of the whole
  word. Empty strings and upper-case inputs are included.
- **P075** For all integers `0 <= a < 100`, `True` means exactly three prime factors counted with multiplicity (for
  example `8 = 2*2*2` and `12 = 2*2*3` are true, while a number with four total prime factors is false).
- **P077** Any integer is accepted. Negative cubes count, and zero counts; the oracle checks an exact integer cube.
- **P095** An empty dictionary is `False`. Every key must be a string, and either every key is lower-case or every key
  is upper-case according to Python's `str.islower()`/`str.isupper()`. Mixed-case, non-string, empty-string, and
  digit-only keys are handled by that rule.
- **P107** `n` is in `[1, 1000]`. Counts are inclusive and the return value must be a two-tuple
  `(even_palindromes, odd_palindromes)`.
- **P111** Tokens are whitespace-separated lowercase letters. The result contains every letter tied for maximum count.
  Empty input returns `{}`; order of dictionary keys is irrelevant.
- **P116** The prose explicitly defines the domain as non-negative integers and ordering by binary one-count then
  decimal value. The contradictory doctest values (which imply ordinary ascending order and include negative inputs)
  are not used. Ties are resolved by decimal value, and the result must be a list.
- **P121** The list is non-empty; positions are zero-based. The result is the sum of odd values at indices
  `0, 2, 4, ...`. Negative odd integers are included in the parity rule.
- **P125** If any whitespace character is present, use `str.split()`. Otherwise, if a comma is present, split on
  commas (preserving empty fields). Otherwise return the number of ASCII lowercase letters whose zero-based alphabet
  position is odd (`a=0, b=1, ...`). The result may therefore be either a list or an integer.
- **P132** The examples are interpreted as requiring a contiguous balanced bracket segment that reaches nesting depth
  2. All bracket-only strings of length at most 4, the supplied examples, and additional unambiguous balanced and
  unbalanced cases are tested. Contested strings where a loose subsequence reading differs (for example `[[][]`) are
  omitted so the grader does not contradict the supplied reference behavior.
- **P160** Operators are `+`, `-`, `*`, `//`, `**`, with normal Python precedence and associativity (including
  right-associative exponentiation and floor division). Operands are non-negative integers; zero denominators are
  excluded. Expected values are computed by evaluating the generated expression in the grader, and results must be
  integral.

