# Grading decisions

## General decisions

- `verifier.py` embeds targeted and edge-case tests for every task and never executes submission code in the grader process. Each call creates an isolated Python subprocess using `sys.executable -I -B -`; submission source is passed through base64, not `eval`/`exec` in the parent.
- Each child is capped at 8 seconds of CPU time, 512 MiB of address space, and 1 MiB of file size. `verify` imposes a 12-second wall-clock timeout and kills the whole process group if it is exceeded. A submission that times out, crashes, prints excessively to `/dev/null`, fails to define the required callable, raises, returns the wrong value, or has a syntax error is `FAIL`.
- `verify` never intentionally raises: unknown task IDs, malformed code, filesystem or subprocess errors, and other internal failures return `FAIL`.
- Equality is the main output comparison. Exact `bool` typing is required for tasks whose specified output is true/false (`P043`, `P075`, `P077`, `P095`, and `P132`); this prevents unrelated truthy values from passing. Container shape is still significant through normal equality.
- Tests stay inside each statement's stated input domain. Unless otherwise noted below, empty or invalid inputs outside the documented domain are not tested. For example, `P035` and `P047` are tested only on non-empty lists, and `P055` is tested with `n >= 1`.
- A few supplied examples are internally inconsistent with their normative prose. Where that occurs, the prose definition is followed; this is noted below.

## Per-task decisions

- **P015**: `n` is treated as a non-negative integer endpoint and the sequence is inclusive. Tested at `0`, small endpoints, and `20`.
- **P019**: Inputs use exactly one space between valid numeral words. Empty input is not tested. Duplicates are stable and irrelevant to the sorted value.
- **P028/P035/P053**: Straightforward value comparisons, including empty string list, negative values, duplicate maxima, zero, and large integers where applicable.
- **P043**: “Distinct elements” means distinct positions. Thus `[0, 0]` is true while `[0]` is false. Empty and single-element lists are accepted as valid and return false.
- **P047**: The normative median definition is followed. For the supplied six-element example, the median is `(6 + 10) / 2 = 8.0`, not the stated `15.0`.
- **P055**: Fibonacci indexing is the conventional one with `fib(1) == fib(2) == 1`; `fib(0)` is not tested. Cases up to `n = 90` distinguish iterative/memoized implementations from exponentially slow recursion.
- **P064**: Vowel checking is case-insensitive. `y`/`Y` counts only as the final character. The embedded `FIX` comment is not part of the specification.
- **P075**: “3 prime numbers” permits repeated prime factors. Thus `8`, `12`, `18`, `20`, `27`, and `75` pass, while prime powers with exponent other than 3, semiprimes, 1, and numbers outside the stated range do not.
- **P077**: Both positive and negative perfect cubes are accepted; the test set includes `0`.
- **P095**: Empty dictionaries are false. A non-string key is false. Otherwise all keys must be strings sharing the same case class; mixed lower/upper keys are false.
- **P107**: “`range(1, n)`, inclusive” is interpreted as integers `1` through `n`, as required by the examples and explanation.
- **P111**: Space-separated wording permits runs of spaces. Empty input is valid and returns an empty dictionary.
- **P116**: The normative prose is followed: non-negative integers are ordered by popcount, then numeric value. For `[1, 5, 2, 3, 4]`, the result is `[1, 2, 4, 3, 5]`; the docstring example showing ordinary numeric order is inconsistent. Negative arrays, also inconsistent with the stated domain, are not tested.
- **P121**: “Even positions” uses Python zero-based indexing, as shown by the examples. Negative odd elements are tested.
- **P125**: Whitespace is checked before commas, and commas are checked before the lowercase odd-order fallback. Empty input is valid and returns integer `0`.
- **P131**: Input is a positive integer. Odd digits include `1`; a number with only even digits returns `0`.
- **P132**: A nested valid bracket subsequence means there are indices `i < j < k < l` forming `[ [ ] ]`. This matches all supplied examples, including the unusual `[]]]]]]][[[[[]` example.
- **P160**: Python precedence is followed, with exponentiation right-associative and floor division/multiplication evaluated left-to-right. Division by zero is not tested because it is undefined rather than an algebraic result.
