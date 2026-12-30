# Grader decisions

## Execution

- `verify` is fail-closed: any invalid task id, non-string source, infrastructure error, syntax/import error, missing function, per-test exception, wrong result, or timeout is `FAIL`.
- Each submission is written to a temporary file and executed by a fresh `sys.executable -I` subprocess. The grader process never `exec`s submission code.
- The subprocess receives all tests at once, has a 6-second wall-clock timeout, a 5-second CPU limit, a 1 GiB address-space limit, and a small file-size limit. It runs in a new process group, and timeouts kill that group. One call is well under the 30-second ceiling.
- Submission stdout/stderr are discarded. Exceptions are captured without requiring error text to match.
- Outputs are compared by value. Numeric outputs use a `1e-9` relative / `1e-12` absolute tolerance; other outputs use exact value and type. In particular, tuples and lists are not interchangeable.
- Inputs outside a task's stated/implicit valid domain are not tested (for example, malformed parenthesis strings for P001, zero/negative bases for P044, or negative exponents for P049).

## Task-specific choices

- **P001**: Input contains balanced top-level parenthesis groups; whitespace is ignored. Empty input returns `[]`.
- **P003**: “Below zero” is strict (`balance < 0`). Exactly zero is not below zero.
- **P021**: An all-equal list is normalized to all `0.0`. Results may contain ints in the input but are compared numerically.
- **P044**: Valid bases are integers 2–9 and `x` is non-negative. Zero converts to `"0"` rather than the empty string.
- **P045**: Area is `base * height / 2`, compared numerically so equivalent int/float arithmetic is accepted.
- **P049**: `n` is non-negative and `p` is positive. Modulo 1 returns 0. Tests include large exponents, so efficient modular exponentiation is expected.
- **P051**: Both lowercase and uppercase English vowels are removed; case of non-vowels is preserved.
- **P068**: Accepts the statement's empty-array case despite the contradictory constraint. Tie-breaking is by first index; zero is even.
- **P079**: Input is a non-negative decimal integer. Zero is `"db0db"`.
- **P087**: Coordinates must be tuples, sorted by row ascending then column descending. Ragged rows and missing values are tested.
- **P091**: Sentences are delimited by `.`, `?`, or `!`. A sentence's first whitespace-delimited word must be exactly `I`; `I'm` does not count.
- **P097**: Unit digit is taken from the absolute value, so the product is non-negative.
- **P108**: Digit sum is signed: only the most significant digit of a negative number is negated. Zero has digit sum 0 and is not counted.
- **P117**: Words are `text.split()` tokens. Consonants are English alphabetic characters that are not vowels, case-insensitively.
- **P122**: “At most two digits” means absolute value at most 99. Only the first `k` elements are considered.
- **P129**: Grid values are a permutation of `1..N*N`, and path length is the number of visited cells. The lexicographically minimum path begins at 1 and repeatedly alternates between 1 and its smallest edge-neighbor; tests include both grid examples and additional small grids.
- **P140**: Runs of exactly 1 or 2 spaces become that many underscores; runs of 3 or more spaces become one hyphen.
- **P142**: Index 0 is square. If an index is divisible by both 3 and 4, the square rule wins because the cube rule excludes multiples of 3.
- **P148**: Planet names are case-sensitive and must be exact members of the eight listed names. The result is a tuple; reversing the endpoints gives the same interval, and identical valid planets give an empty tuple.
- **P150**: Standard primality is used: `n < 2` is not prime, including negative values; 2 is prime. The returned `x`/`y` objects are not copied or normalized.
