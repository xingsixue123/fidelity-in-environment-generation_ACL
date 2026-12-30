# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. It is
self-contained and uses only the standard library. The task statements are the
authority; the explicitly supplied reference answers were used for compatibility
checks, not loaded as grading oracles. No network, downloads, or installed
packages were used.

## Execution and comparison

- Every call runs the submitted source in a fresh `sys.executable` subprocess,
  using isolated Python mode (`-I`), a temporary working directory, and a module
  named `submission`. Imports, helper functions, module globals, and top-level
  statements are allowed. `if __name__ == "__main__"` blocks are not run.
- One worker handles all cases for that submission. Calls receive fresh argument
  objects; argument mutation is permitted. Several cases are repeated among
  unrelated cases, so stale counters, cached mutable outputs, and other state
  that changes a function's answer are detected.
- The worker has an **8-second wall deadline**, a **6-second CPU soft limit**
  (7 seconds hard), **1 GiB address-space limit**, **8 MiB file-size limit**,
  64 open descriptors, and disabled core dumps. The parent kills the worker's
  process group on completion or timeout. BLAS/OpenMP thread counts are set to
  one so ordinary numpy use does not create a large thread pool. Every task
  uses the same limits. Tested cases are modest enough for straightforward
  implementations, including the supplied quadratic prefix-sum solution and
  direct exponentiation solution.
- Standard output and standard error go to `/dev/null`; printing does not affect
  correctness. Syntax/import errors, exceptions (including `SystemExit`), missing
  or non-callable functions, premature exits, exhausted resources, and timeouts
  return `FAIL`. Unknown IDs, non-string API arguments, and source longer than
  2 MiB also return `FAIL`. The public entry point catches all exceptions.
- Only input cases go to the worker. Expected answers and comparisons stay in
  the parent. Results cross the boundary as bounded, tagged JSON, **never
  pickle**. The tags preserve lists versus tuples and booleans versus numbers.
  Result files must be regular files, at most 8 MiB; individual strings are
  limited to 200,000 characters, containers to 20,000 elements, and nesting to
  eight levels. These limits exceed every required result in the suite.
- List, tuple, string, and boolean outputs must have the stated kind, order,
  shape, and value. List/tuple subclasses are accepted. Integral and real numeric
  scalar outputs are accepted by value, including numpy numeric scalars;
  `numpy.bool_` is accepted for boolean answers. Integer-answer tasks require
  exact numeric equality; booleans are not substituted for numbers. Arrays,
  generators, stringified answers, NaNs, and infinities are rejected.
- P021 uses `math.isclose(rel_tol=1e-9, abs_tol=1e-12)` elementwise. P045 uses
  `rel_tol=1e-9, abs_tol=0`: a tiny positive area cannot be replaced by zero.
  There is no rounding tolerance on other tasks.
- Inputs combine hand-picked boundaries, exhaustive small domains where useful,
  and deterministic generated cases with a separate fixed seed per task. Case
  order is shuffled deterministically. Oracles are cached in the parent; each
  submission still gets a fresh process. The finite suite is a behavioral test,
  not a proof of correctness for every possible input. Process/resource isolation
  is not a full operating-system security sandbox for deliberately hostile code.

## Per-task interpretations and coverage

Case counts include five repeat cases per task.

| ID / function | Valid inputs and interpretation | Comparison and coverage |
| --- | --- | --- |
| **P001** `separate_paren_groups` | Balanced strings composed of `(`, `)`, and ordinary ASCII spaces. Empty and space-only strings are valid. Groups are maximal balanced components at depth zero; remove spaces within groups. Malformed parentheses and unrelated characters are outside the tested domain. | Exact list of strings. **487 cases**: all balanced strings through six pairs with/without internal spaces, nesting depth 160, 400 adjacent groups, and generated balanced strings. |
| **P003** `below_zero` | Lists of integers, including empty lists, zeros, and arbitrarily signed amounts. The starting balance is zero. Return true only if some prefix sum is strictly negative; touching zero is allowed. | Boolean. **315 cases**: exhaustive short lists, negative prefixes followed by recovery, withdrawals covered by deposits, late overdrafts, and integers beyond machine precision. |
| **P021** `rescale_to_unit` | At least two finite real values with distinct minimum and maximum. Preserve input order and multiplicity; output `(x-min)/(max-min)`. All-equal lists are omitted: no linear function can map the same value to both 0 and 1, and the statement gives no fallback. NaNs, infinities, and arithmetic-overflow regimes are omitted. | List of numerics with the tolerance above. **137 cases**: reversed and unsorted inputs, repeated extrema, negatives, adjacent representable values, asymmetric interiors, and scales from `1e-150` to `1e150`. |
| **P044** `change_base` | Nonnegative integer `x`; integer base 2 through 9. The result is the usual positional representation with no prefix or leading zeroes. Zero is `"0"`. Negative numbers and bases below 2 are omitted because sign/unary conventions are unspecified. | Exact string. **549 cases**: every base, zero and small numbers, powers of each base and their neighbors, and values up to 256 bits. |
| **P045** `triangle_area` | Nonnegative finite integer/float side and perpendicular height; zero yields a degenerate triangle of area zero. Area is `a*h/2`. Negative dimensions and nonfinite/overflowing arithmetic are omitted. | Numeric with relative tolerance above. **171 cases**: integer and fractional dimensions, odd products, swapped pairs, zero, large values, and nonzero areas as small as `5e-201`. |
| **P049** `modp` | Integer exponent `n >= 0` and positive integer modulus `p`. Expected value is exact `2**n mod p`. In particular, modulus 1 returns zero, including when `n == 0`. Negative exponents and nonpositive moduli are omitted. | Exact numeric equality. **539 cases**: exhaustive small exponent/modulus pairs, given examples, composite and power-of-two moduli, large integers, and exponent 100,000. Modular exponentiation is the oracle; direct integer exponentiation and iterative reduction are both fast enough on these tests. |
| **P051** `remove_vowels` | Strings; remove exactly ASCII `a,e,i,o,u` in either case. `y` is retained. Preserve every other character, including spacing, line breaks, punctuation, digits, NULs, and Unicode characters. No accent normalization or language-specific vowel inference is required. | Exact string. **118 cases**: empty and all-vowel strings, mixed case, repeated vowels, nonletters, and long/generated strings. |
| **P068** `pluck` | Lists of nonnegative integers with length up to 10,000, **including empty lists** as explicitly specified in the prose/example despite the contradictory lower-bound constraint. Choose the least even value and its first zero-based index; zero is even. No evens means `[]`. | Exact list of numerics. **454 cases**: exhaustive short arrays, repeated minima, all-odd arrays, zero, large integers, and length-10,000 endpoint cases. |
| **P079** `decimal_to_binary` | Nonnegative integers; usual binary digits without `0b` or leading zeroes, enclosed by `db` on both ends. Zero is `"db0db"`. Fractions and negatives are omitted because no sign/fraction format is specified and the stated payload alphabet is only 0 and 1. | Exact string. **232 cases**: small values, powers of two and neighbors, sparse/dense bit patterns, and values up to 513 bits. |
| **P087** `get_row` | Ragged lists of integer lists and an integer target. Empty outer and inner lists are valid. Return every matching zero-based coordinate, ordered by row ascending then column descending. | Exact list of 2-tuples. **143 cases**: examples, multiple matches in one row, empty rows, absent targets, negative/large values, and generated ragged matrices. |
| **P091** `is_bored` | Split on each `.`, `?`, or `!`, ignore surrounding whitespace and empty fragments, and test whether the first whitespace-separated token is exactly uppercase `I`. The initial and final unterminated fragments are sentences. Interior occurrences and prefixes such as `It`, `Ice`, `III`, lowercase `i`, `I'm`, and `I,` do not match this token convention. | Exact numeric count. **163 cases**: all delimiters, adjacent/repeated delimiters, leading whitespace, multiple spaces, internal `I`, and generated multiword sentences. See compatibility decision below for omitted tokenization edges. |
| **P097** `multiply` | Any signed integers, including zero. A unit digit is the last digit of the magnitude: `(abs(a)%10)*(abs(b)%10)`. The minus sign never contributes. | Exact numeric equality. **736 cases**: exhaustive pairs from -12 through 12, every digit/sign combination, example cases, trailing zeroes, and large integers. |
| **P108** `count_nums` | Lists of signed integers, including empty lists and zero. A negative number contributes a negative **first digit only**, followed by positive remaining digits. Count each occurrence whose resulting sum is strictly greater than zero. | Exact numeric count. **565 cases**: every singleton from -350 through 100, sums below/equal/above zero, internal/trailing zeroes, duplicate entries, and large values. |
| **P117** `select_words` | Strings containing ASCII English letters and ordinary spaces only. Split into nonempty words; allow repeated and leading/trailing spaces. `n` is a nonnegative integer (the convention in which zero is natural). Consonants are letters other than `a,e,i,o,u`, ignoring case; `y` is a consonant. Preserve original spelling, order, and duplicates. | Exact list of strings. **215 cases**: supplied examples, zero consonants, all-vowel words, uppercase consonants/vowels, `y`, repeated words, and generated text/counts. |
| **P122** `add_elements` | Nonempty integer arrays of length 1 through 100; `1 <= k <= len(arr)`. Sum qualifying values only among the first `k` positions. At most two **digits** means `abs(value) < 100`, including zero: a minus sign is not a digit. Preserve the sign in the sum. | Exact numeric equality. **278 cases**: all prefix lengths of boundary arrays, -100/-99/-10/-9 and 9/10/99/100, empty qualifying subsets, and large values beyond the prefix. |
| **P129** `minPath` | Square grids of size at least 2 containing each integer from 1 through `N*N` exactly once; positive integer `k`. A path visits exactly `k` cells. Start anywhere, use only orthogonal in-bounds moves, and permit revisits. Compare full value sequences lexicographically, not by sum. | Exact list of numerics. **283 cases**: all 24 permutations of a 2x2 grid at lengths 1 through 7, corner/edge/interior minima, a nonadjacent global second-smallest value, odd/even lengths, and a 20x20 grid at length 101. The independent oracle uses dynamic programming over every possible starting cell, rather than assuming the alternating-path shortcut. |
| **P140** `fix_spaces` | Strings; transform maximal runs of the literal ASCII space. Lengths 1 and 2 become one and two underscores respectively; lengths 3 or more become a single hyphen. Leading/trailing runs are included. Other whitespace and existing underscores/hyphens are preserved. | Exact string. **242 cases**: empty strings, runs 1 through 29 in all positions, mixed run lengths, tabs/newlines, and a 10,000-space run. |
| **P142** `sum_squares` | Lists of signed integers, including empty lists. Use zero-based indexes. Square at multiples of 3 (including 0); otherwise cube at multiples of 4; otherwise leave the value unchanged. Multiples of 12 use the square rule. Return the total. Input mutation is not required or prohibited. | Exact numeric equality. **222 cases**: examples, isolated nonzero entries at indexes 0 through 48, negative cube values, repeated index periods, and large integers. |
| **P148** `bf` | String planet names, matched exactly and case-sensitively against the eight listed names. Return planets strictly between the endpoints, ordered away from the Sun regardless of argument order. Identical/adjacent endpoints and either invalid name produce `()`. No trimming or case normalization. | Exact tuple of strings, including a real singleton tuple for `("Earth", "Mercury")`; the example's `("Venus")` is read as the intended singleton tuple, in agreement with the explicit return-type requirement. **307 cases**: every ordered valid pair and invalid strings in either position. |
| **P150** `x_or_y` | Integer `n`; tested `x` and `y` are signed integers, including zero and large magnitudes. Prime means an integer at least 2 with no nontrivial positive divisors. Negative values, 0, and 1 select `y`; 2 selects `x`. Return the selected value unchanged. | Exact numeric equality. **660 cases**: every `n` from -30 through 500, prime squares, semiprimes, Carmichael numbers, pseudoprimes, larger primes including `2**31-1`, and randomized distinct alternatives. |

### P091 compatibility decision

The reference supplied as correct tests `sentence.strip().startswith("I ")`.
That leaves a discrepancy for a fragment consisting solely of `I`, and for a
tab/newline immediately after `I`. The statement does not specify tokenization
in detail. The suite therefore **does not use those inputs to reject a
submission**: matching sentences have multiple words and an ordinary space
after `I`. Both a normal word-token implementation and the supplied reference
pass. Whitespace before sentences and newlines elsewhere are still covered.

## Validation

`test_verifier.py` supplies 20 independent correct implementations, 53 deliberate
semantic mutations, wrong constant implementations for every task, manual
oracle checks, and execution/protocol regressions. The correct implementations
include argument mutation, helpers/imports, and iterative modular reduction.
The regressions cover syntax errors, missing functions, exceptions, early exits,
large stdout/stderr output, invalid result types, nonfinite results, excessive
result lengths, top-level/function infinite loops, a sleeping function, parallel
calls, and absence of submission globals in the parent process.

Commands used:

```sh
python3 test_verifier.py --references <data>/correct_answers
```

All 20 supplied references and all 20 independent correct implementations pass;
all 53 semantic mutations and all execution-error cases fail as intended.
Ordinary calls took roughly 0.02–0.05 seconds in the available environment;
hang tests complete at the CPU or wall deadline. The available interpreter is
Python 3.10.12 and has no numpy installed. The implementation uses APIs available
in the required Python 3.12 environment, but Python 3.12/numpy execution could not
be directly exercised here. Grading does not require the source task directory,
reference directory, test script, or any other data files at runtime.
