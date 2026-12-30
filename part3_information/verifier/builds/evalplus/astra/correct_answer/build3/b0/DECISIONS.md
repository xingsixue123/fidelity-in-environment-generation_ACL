# Hidden grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"` for all 20 tasks.
It is standalone and needs only the standard library. The task statements and
the reference directory explicitly supplied by the user were the only source
material. No downloads, package installations, or external task implementations
were used. References are validation inputs, not runtime dependencies or oracles.

## Execution and comparison

- Each verification starts a fresh `sys.executable` subprocess with `-I -B`.
  The submitted source is compiled and executed only there, as module
  `submission`; `if __name__ == "__main__"` blocks are not run. Imports, helpers,
  classes, and ordinary top-level code are allowed. The required name must be
  callable. No missing imports or annotations are injected.
- The full batch has a 12-second wall timeout and a 10-second CPU limit, including
  import and compilation. It also has a 1 GiB address-space limit, an 8 MiB file
  limit, a 64-descriptor limit, and no core dumps. Numerical library thread counts
  are limited to one. Ordinary implementations complete well below these limits;
  the tests do not require unusual asymptotic optimizations.
- Standard output and standard error go to `/dev/null`, so debug printing does
  not change the verdict or consume unbounded capture memory. Typed JSON results
  travel through a separate file descriptor. The parent computes expectations
  and compares results; the submission never receives expected answers. No
  pickle or other executable result format is read by the parent. Result size,
  nesting depth, and total packed items are bounded.
- Missing functions, unsupported results, syntax errors, exceptions including
  `SystemExit`, early process exit, malformed/truncated results, resource failures,
  and timeouts produce `FAIL`. Invalid verifier arguments also produce `FAIL`.
  The public function catches `BaseException`. Cleanup kills the process group,
  including ordinary descendants, and has bounded waits. One call normally takes
  much less than a second here, and the configured timeout plus cleanup is below
  approximately 30 seconds.
- Every call receives fresh JSON-decoded arguments. Mutating an input is allowed:
  the statements do not prohibit it. Results are recorded immediately. Multiple
  calls share the same loaded submission, exercising normal function reuse;
  several early cases are repeated after the main batch to check state leakage.
- Strings and booleans must have the requested type and exact value. Lists and
  tuples must match the requested structure, length, order, and values. In
  particular, `get_row` returns a list of tuples, and `bf` returns a tuple, even
  for a singleton. Generators, sets, and NumPy arrays are not substitutes for the
  requested list/tuple containers. Numeric scalar values may be Python or
  compatible `numbers.Integral`/`numbers.Real` values (including ordinary NumPy
  integer/float scalars); booleans are not numeric answers. Integral and floating
  answers that are numerically equal are accepted for exact numeric tasks.
- P021 and P045 use finite numeric comparison with `rel_tol=1e-9` and
  `abs_tol=1e-12`. All other numeric tasks use exact equality. NaN and infinity
  are always rejected. Negative zero compares equal to zero.
- Generated cases use a private, fixed `random.Random` seed for each task.
  Explicit cases, exhaustive small domains, randomized families, and repeated
  calls are all deterministic. Temporary working directories and the result
  file are created beside the verifier and removed; that directory must be
  writable. Verification does not read the source-material directories.

This is finite behavioral testing, not a proof over all possible inputs. The
subprocess and resource limits contain ordinary faulty submissions; they are
not an operating-system security sandbox against deliberately hostile code
with filesystem access, process introspection, or sandbox escape techniques.
There is no source-pattern matching or special recognition of supplied answers.

## Per-task interpretation and coverage

All tasks use the execution limits above. Inputs have the stated Python types;
bool-as-int, malformed argument counts, and other unstated type coercions are not
tested. Bounds listed as coverage sizes describe the tests, not extra claims
about the mathematical domain.

| Task | Valid domain and chosen meaning | Important coverage and comparison |
| --- | --- | --- |
| P001 `separate_paren_groups` | Balanced strings over `(`, `)`, and ASCII space. Empty and space-only strings represent no groups. Ignore spaces everywhere; a group ends whenever nesting returns to zero. Unbalanced strings and other characters are outside the contract. | Every balanced string through five pairs, generated nesting with spaces inside groups, 256 levels of nesting, 500 adjacent groups. Exact list of strings. |
| P003 `below_zero` | Lists of integers, including empty lists, zero operations, and arbitrarily signed amounts. A strictly negative prefix balance is sufficient even if the final balance recovers. Exactly zero is safe. | Exhaustive lists through length six over `{-2,0,3}`, recovery and exact-zero cases, generated safe/unsafe pairs, long histories, very large integers. Exact bool. |
| P021 `rescale_to_unit` | At least two finite real numbers with distinct minimum and maximum. Preserve input order and duplicates; use `(x-min)/(max-min)`. Constant lists are excluded because no transform can send the same value to both 0 and 1. NaN, infinities, and overflowing subtraction are excluded. | Reversed endpoints, negatives, repeated extrema, mixed signs, tiny/large scales, large common offsets, generated lists through length 120. List structure is exact; elements use the floating tolerance. The reference's all-zero constant-list convention is not imposed. |
| P044 `change_base` | Nonnegative integer `x`; integer radix 2 through 9. Standard positional notation without leading zeroes; zero is `"0"`. Negative numbers, unary/base-zero, and radix 10 or greater are excluded. | Every `x` from 0 through 100 in each radix; powers and their immediate neighbors; generated integers through 256 bits. Exact string. |
| P045 `triangle_area` | Nonnegative finite numeric side and height, including zero as the degenerate case; area is `a*h/2`. Negative geometric lengths and non-finite/overflowing inputs are excluded. | Odd/even integer products, zero, fractional values, exchanged dimensions, small and large scales, generated fractions. Numeric floating tolerance. |
| P049 `modp` | Nonnegative integer exponent and positive integer modulus, including modulus 1. The mathematical result is `pow(2,n,p)`; `2**0 % 1` is 0. Negative exponents and nonpositive moduli are excluded. | Zero exponent; even, odd, prime, composite, and power-of-two moduli; large moduli; exponents through 1,000,000. Both direct exponentiation and a linear modular loop are practical at the selected sizes. Exact numeric result. |
| P051 `remove_vowels` | Arbitrary strings. Vowels are ASCII `a,e,i,o,u` in either case; `y` and accented letters are retained. All other characters and their order are preserved. | Individual characters, upper/lower mixtures, all-vowel strings, whitespace, punctuation, digits, Unicode, and long/generated text. Exact string. |
| P068 `pluck` | Lists of nonnegative integers, up to the stated 10,000 elements. Empty input is explicitly allowed by the prose/examples despite the lower-bound constraint. Return the smallest even value and its first index, or `[]`. Zero is even. | Exhaustive short arrays, absent evens, duplicate minima and zeroes, arbitrary-size integers, first/last positions, and 10,000-element cases. Exact list. |
| P079 `decimal_to_binary` | Nonnegative integers, including zero. Return `db`, the ordinary binary digits without leading zeroes, then `db`; zero is `db0db`. Negative and fractional inputs have no specified format and are excluded. | Values 0–255, powers of two and adjacent values, random bit patterns, and up to 1,025 binary digits. Exact string. |
| P087 `get_row` | Ragged lists of integer lists and an integer target. Empty outer/inner lists, negative values, and repeated matches are valid. Rows increase; columns decrease within each row. | Repeated matches per row, empty rows interspersed with matches, absent targets, generated ragged shapes, and a dense 3,750-match case. Exact list of coordinate tuples. |
| P091 `is_bored` | Strings of words separated by spaces, with `.`, `?`, `!` as sentence delimiters. Leading/trailing spaces and repeated delimiters are allowed. The capitalized word `I` at the start counts; `Ice`, `Iceland`, `Inside`, `I'm`, lowercase `i`, or an internal `I` do not. See the reference discrepancy below for standalone `I`. | Each delimiter and mixed/repeated delimiters, multiple spaces, positive sentences, near-miss prefixes, empty fragments, internal occurrences, generated sentence sequences. Exact numeric count, with the explicitly documented alternatives for standalone `I`. Unspecified quotation/punctuation conventions and non-space word separators are not used. |
| P097 `multiply` | Any two integers. Unit digits are those of the absolute values; signs do not affect the result. | Exhaustive pairs from -19 through 19, supplied examples, zero endings, random mixed signs, and integers through 201 digits. Exact numeric result. |
| P108 `count_nums` | Integer lists, including empty lists and zero. For a negative integer, negate only its most significant decimal digit, then add all remaining digits normally. Count sums strictly greater than zero. | Every singleton from -1100 through 200, zero-sum boundaries, negative values with positive sums, repeated elements, large integers, and generated mixed arrays. Exact numeric count. |
| P117 `select_words` | ASCII letters and ASCII spaces; words are nonempty space-delimited tokens. `n` is a nonnegative integer, accepting 0 as a natural-number convention. Consonants are all English letters except `aeiou`, case-insensitively; `y` is a consonant. Keep spelling, order, and duplicates. | Empty/space-only input, uppercase vowels, all vowels, `y`, repeated words, multiple spaces, zero or excessive consonant counts, and generated mixed-case words. Exact list of strings. |
| P122 `add_elements` | Nonempty integer lists of length at most 100, `1 <= k <= len(arr)`. Count decimal digits of the magnitude: `-99` has two digits, and its signed value contributes to the sum. Include exactly the first `k` positions and values with magnitude below 100. | Every singleton from -110 through 110, all prefix lengths of a boundary list, negative and positive three-digit cutoffs, ignored suffixes, large integers, and generated valid lengths/prefixes. Exact numeric sum. |
| P129 `minPath` | Square permutations of `1..N*N`, `N>=2`, positive `k`; four orthogonal neighbors only; visits may repeat. The length is the number of visited cells. | Every 2×2 permutation at six lengths, shuffled grids of sizes 3, 4, 5, 8, 12, varied positions of 1, odd/even lengths, and a 1,001-cell path. Exact list of values. The oracle uses the alternating-path proof below. |
| P140 `fix_spaces` | Arbitrary strings; only ASCII space is replaced. Each maximal run of one/two spaces becomes one/two underscores; each run of three or more becomes one hyphen. Existing hyphens/underscores and all other whitespace are preserved. | Exhaustive strings through length five over space/`a`/underscore/hyphen, leading/trailing runs, long runs up to 10,000 spaces, embedded tabs/newlines and Unicode whitespace, generated mixed runs. Exact string. |
| P142 `sum_squares` | Integer lists, including empty lists and negatives. Use zero-based indices. Multiples of 3 are squared, including 0 and indices also divisible by 4; remaining multiples of 4 are cubed; other entries contribute unchanged. | Individual nonzero probes at every index through 60, overlaps at 0/12/24/etc., signed values, large integers, empty input, generated lists through length 200. Exact numeric sum. |
| P148 `bf` | String planet names, case-sensitive and exactly spelled as listed. Invalid names in either position return `()`. Return only planets strictly between the endpoints in Sun order, regardless of argument order. Identical or adjacent planets yield `()`. | All 64 valid ordered pairs, identical names, invalid capitalization/spelling/whitespace, and invalid names in either/both positions. Exact tuple; the example `("Venus")` is interpreted as the explicitly requested singleton tuple `("Venus",)`. |
| P150 `x_or_y` | Integer `n` and integer choices `x,y`; return `x` precisely for primes. Negative integers, 0, and 1 are not prime; 2 is prime. | All `n` from -30 through 1000, squares and semiprimes, Carmichael numbers, larger primes, generated values, zero/negative/large/equal choices. Largest `n` is about 1.02 million. Exact numeric result. No additional type-polymorphism requirement is imposed on `x,y`. |

### P091 supplied-reference discrepancy

The statement's definition includes a one-word sentence `I`. The supplied
reference instead tests `fragment.strip().startswith("I ")`, so it excludes
that sentence. To preserve both the literal interpretation and the user-labeled
correct reference, such cases accept either the count including all standalone
`I` fragments or the count excluding all of them. They do not accept arbitrary
intermediate counts. Ordinary multiword sentences still have one exact expected
count. No other reference-specific exceptions are made.

### P129 oracle justification

Every cell can be extended to a walk of any required finite length, since the
grid has neighbors and revisits are allowed. The lexicographically least walk
must therefore start at 1 and then take its smallest orthogonal neighbor `m`.
From `m`, returning to 1 is available and is the least possible next value.
The result repeats `1,m,1,m,...`, truncated to exactly `k` cells. The test suite
also validates this oracle by exhaustively enumerating every walk of lengths
1 through 7 for every 2×2 permutation.

## Validation

Run `python3 test_verifier.py`. To additionally check the supplied programs,
use `python3 test_verifier.py --references /path/to/ref_A`.

The retained tests include independent correct implementations for every task,
deliberately wrong implementations for every task, exact/approximate comparison
checks, exhaustive small-grid oracle validation, malformed/missing programs,
exceptions during import and calls, non-finite and oversized results, output
spoofing through stdout, custom equality objects, invalid verifier arguments,
and import/call/sleep/fork timeout cases. Timeout regression tests temporarily
shorten the parent deadline to keep the test suite fast; production defaults
are unchanged. Correct implementations that print or mutate inputs are included.

Observed results: all 20 supplied references and all 20 independent correct
programs passed; all 47 deliberately wrong programs failed; all six regression
test groups passed. There are 12,783 total cases across the 20 task batches.
A separate check with the unchanged production limits rejected an infinite
import loop in 10.27 seconds and rejected a 2 GiB allocation in 0.04 seconds.
Validation ran on the workspace's Python 3.10.12; the implementation uses
standard-library APIs supported by the requested Python 3.12 environment, but
was not executed under Python 3.12 here.
