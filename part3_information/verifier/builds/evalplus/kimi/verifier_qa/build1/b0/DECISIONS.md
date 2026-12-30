# Grading decisions

## Common behavior

- The fixed inputs are built into `verifier.py`; no random inputs, alternate hash seeds, network access, or external files are used. All statement examples and important boundary cases are included, along with deterministic larger cases.
- The source is compiled and executed exactly as submitted, without imports, Markdown extraction, or other preprocessing. Its namespace uses `__name__ == "__main__"`, so a guarded demo block runs. A top-level exception, missing/non-callable function, syntax error, output-carrying exception, or timeout fails the submission. Printing is ignored.
- Each submission runs in a subprocess started with `sys.executable`. Each function input then runs in a fresh forked child, so global-state changes do not leak between inputs. Mutating arguments is allowed. Top-level execution has a 4-second limit, each input has a 4-second wall/CPU limit, and the parent enforces a 28-second overall deadline. Reference implementations take milliseconds, so this implements `max(4 s, 4 x reference time)` as 4 seconds per input. Slow correct algorithms therefore pass when they fit these limits.
- The runner applies best-effort resource limits: 512 MiB address space, 64 open files, 1 MiB output files, and CPU deadlines. Timed-out process groups are killed. This is not a complete OS security sandbox against deliberately malicious code.
- Except for P021 and P045, results use Python `==` and require the resulting truth value to be true. Numeric equalities such as `1 == True` and `6.0 == 6` pass; lists do not stand in for tuples. Errors or ambiguous array comparisons fail.
- P021 must return a list of the same length. Each value has absolute tolerance `1e-6`; endpoints need not be exactly 0 and 1. A tuple or numpy array fails. P045 uses scalar absolute tolerance `1e-6`.
- Lists contain at most 70 values and strings at most about 650 characters. Valid inputs only are tested: no negative P044/P079 integers, no P049 modulus below 1, no all-equal P021 lists, no P091 strings starting with `I,` or `I'm`, and no lowercase/space-padded P148 planet names. Non-breaking spaces are not used.

## Per-task inputs and semantics

| Task | Fixed-test decisions |
| --- | --- |
| P001 | Empty input returns `[]`. Only U+0020 is ignored while grouping. Tests include adjacent groups, nested groups, multiple groups, and depth 18. Spaces-only input is not tested. |
| P003 | Includes empty operations, exact-zero balances, first/later withdrawals, and repeated operations up to magnitude `1e9`. Strictly negative balance, not zero, returns true. |
| P021 | Includes integers, negative values, duplicates, very small/large finite scales, and a 70-element list. Every tested list has distinct extrema. |
| P044 | Bases are 2 through 9 and `x >= 0`. Zero is tested at multiple bases and must return `"0"`; large positive conversions are included. |
| P045 | Tests integer/float sides and heights, zero, fractional values, and large values. Expected area is `a*h/2` with absolute tolerance `1e-6`. |
| P049 | Uses `pow(2, n, p)` semantics for `0 <= n, 1 <= p <= about 1.05e6`. Prime, composite, even, and `p == 1` moduli are tested, including `modp(0, 1) == 0`. Linear modular multiplication is acceptable; enormous intermediate powers are not specially required. |
| P051 | Removes only `aeiouAEIOU`; `y` and `Y` remain. Empty text, mixed case, tabs, newlines, carriage returns, and Chinese characters are tested, with all non-vowels preserved exactly. |
| P068 | Tests empty/all-odd arrays, zero, duplicate minima, earliest-index tie breaking, and larger arrays. The result is `[smallest_even_value, first_index]` or `[]`. |
| P079 | Includes zero (`"db0db"`), powers-of-two boundaries, and integers around `1e31` and above. |
| P087 | Uses empty/ragged grids up to 8 by 14, repeated and negative targets, and absent targets. Coordinates are tuples ordered by ascending row then descending column. |
| P091 | Splits at `.`, `?`, and `!`, strips surrounding whitespace, and counts only sentences beginning exactly with capital `I` followed by U+0020. Empty text, standalone `I`, lowercase `i `, initial spaces, and no space after a delimiter are tested. `I,` and `I'm` are not tested. |
| P097 | Unit digits are decimal digits after ignoring sign: `abs(value) % 10`. Negative operands, zero, and magnitudes around `1e10` are tested heavily; Python's negative `% 10` behavior is not used. |
| P108 | For negatives, the leading digit is negative and remaining digits are positive. Tests include zero, many sign/digit boundaries, and integers around `1e85`. |
| P117 | Words are whitespace-separated ASCII letters. Vowels are only `aeiouAEIOU`; `y/Y` are consonants. Tests include empty strings, repeated spaces, uppercase words, and `n == 0`, which selects words with no consonants. |
| P122 | The sign is not a digit, so exactly `-99 <= value <= 99` qualifies. Only the first `k` entries are considered. Negative two-digit values, boundaries at +/-99/+/-100, and varying `k` are tested repeatedly. |
| P129 | Tests square grids of sizes 2 through 5 and path lengths 1 through 25, with 1 at corners, edges, and interiors. The lexicographic optimum is checked by value sequence; revisiting cells is allowed. The 25-step cases exclude exhaustive `4^k` search while allowing polynomial solutions. |
| P140 | Runs of one/two U+0020 spaces become one/two underscores; runs of three or more become one hyphen. Empty strings, run boundaries, long runs, tabs, newlines, carriage returns, and Chinese characters are tested; non-spaces remain unchanged. |
| P142 | Index multiples of 3 take precedence and are squared; other multiples of 4 are cubed. Tests include empty/negative lists, the index-12 overlap, and values up to `3e9`. Large exact-integer cases reject precision-losing float-only implementations, while exactly equal floats such as `6.0` pass. |
| P148 | Planet names are exact and case-sensitive. Tests include both endpoint orders, adjacent/same planets, all output lengths, and invalid names such as `Pluto`, empty strings, and misspellings. The result must be a tuple. Lowercase and padded names are not tested. |
| P150 | Every `n < 2`, including tested values down to -101, returns `y`. Prime/composite cases extend through 7921, including 7919 and 7921. Both integer and string `x/y` values are used. Linear trial division fits the time limit. |

## Validation

The grader was exercised on all 20 reference implementations, independent conventional solutions, deliberately wrong implementations for every task, required numeric/type-equivalence cases, malformed Markdown and missing imports, top-level exceptions, missing functions, and an infinite loop. All 20 reference implementations passed; the deliberate failures failed. P129's greedy reference was also checked against an independent dynamic-programming path optimizer on every fixed grid.
