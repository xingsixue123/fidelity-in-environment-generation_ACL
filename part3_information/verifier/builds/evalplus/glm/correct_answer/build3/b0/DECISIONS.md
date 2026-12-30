# Hidden grader decisions

## General execution and comparison
- `verifier.py` exposes only the required `verify(task_id, code)` interface and never deliberately raises. All malformed IDs, oversized/non-string submissions, filesystem errors, timeout conditions, and unexpected failures return `"FAIL"`.
- Every individual function call is executed in a fresh `sys.executable` subprocess. Each test gets an 8-second wall-clock timeout; all submission output is discarded. The worker imports the source as the `submission` module, confirms the requested function is directly defined there, and catches all exceptions.
- Tests use exact type-aware comparisons for lists and tuples, with exact float equality. The task examples and generated cases stay within the constraints stated by each problem.
- Serialization uses JSON, so tests intentionally expect JSON-native return values. All requested outputs in this batch are lists, tuples, strings, numbers, or booleans.
- A submission must define the target function directly in the submitted module. Imports, helper functions, and additional definitions remain allowed.

## Task-specific validity decisions
- **P001:** Spaces may appear anywhere and are ignored. Inputs only contain parentheses and spaces.
- **P003:** The empty list has no prefix balance below zero and returns `False`; the trigger is strictly `< 0`.
- **P021:** Inputs have at least two numeric values. Constant inputs return a list of zeroes.
- **P044:** Accept nonnegative decimal integers and bases 2 through 9, matching the statement and reference.
- **P045:** Side/height values may be integers or floats; arithmetic output is compared exactly.
- **P049:** `n` and `p` are positive/nonnegative integers as shown. A large exponent tests modular rather than naive unbounded expansion.
- **P051:** Removes both lowercase and uppercase English vowels and preserves every other character, including newline.
- **P068:** The empty array is accepted despite the nominal length constraint, as the statement explicitly requires it. Evenness is integer parity; zero is even.
- **P079:** Accepts nonnegative decimal integers; zero is represented as `db0db`.
- **P087:** Jagged and empty rows are allowed. Coordinates are row-major, then descending by column within a row.
- **P091:** A boredom is a `.`/`?`/`!`-delimited sentence whose first whitespace-separated word is exactly `I`. No sentence with a bare `I` is intentionally excluded by the tests, but the semantic rule is applied strictly.
- **P097:** Uses the mathematical unit digit, so negative inputs use their final decimal digit and positive unit digit.
- **P108:** For a negative integer, the leading signed decimal digit is negative and subsequent digits are positive.
- **P117:** Inputs contain only English letters/spaces and `n` is a natural number. Consonants are English letters other than case-insensitive vowels.
- **P122:** An element has at most two digits when its absolute value is `< 100`; only the first `k` elements contribute.
- **P129:** Grids are valid permutations of 1..N². Expected paths are generated from the lexicographic minimum edge-moving walk and include repeated cells where beneficial.
- **P140:** Run lengths of 1 or 2 spaces become that many underscores; lengths greater than 2 become one hyphen.
- **P142:** Multiple-of-3 handling has precedence over multiple-of-4 handling.
- **P148:** Planet names are the eight named planets with case-sensitive spelling. Equal valid endpoints have no planets between them, and either invalid endpoint returns an empty tuple.
- **P150:** Primality uses the standard definition for integers, with `n < 2` treated as non-prime.
