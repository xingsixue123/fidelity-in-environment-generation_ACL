# Grading Decisions

This document records the global architecture and per-task grading decisions for `verifier.py` across all 20 tasks in this batch.

---

## Global Decisions

### Subprocess Execution & Safety
- **Process isolation:** Every `verify(task_id, code)` call spawns a fresh `sys.executable` subprocess running `_runner.py` in a new session (`start_new_session=True`) with a fresh temporary working directory (`tempfile.TemporaryDirectory`). Submission code is never executed inside the grader process.
- **Unforgeable verdict IPC:** The parent opens an OS pipe (`r_fd, w_fd`) passed via `pass_fds=(w_fd,)` and sends `{task_id, code, nonce}` over `stdin`. Submission `stdout` and `stderr` are redirected to `DEVNULL` so arbitrary prints or debug output cannot corrupt verdicts or block pipes. `_runner.py` marks `w_fd` non-inheritable (`FD_CLOEXEC`), loads tests, removes the grader directory from `sys.path` and unloads `task_tests` from `sys.modules`, executes the submission inside an isolated module namespace (`__name__ = "__submission__"` so `if __name__ == "__main__":` blocks do not run), runs all tests, writes `PASS:<nonce>\n` to `w_fd` only if every test passes, and exits via `os._exit(0)` so `atexit` hooks or background threads cannot hang the grader.
- **Timeout & cleanup:** Each task has a wall-clock timeout (5.0 s for most tasks; 8.0 s for `P129`). On timeout or error, the entire process group is terminated with `SIGKILL`. Inside the subprocess, `RLIMIT_CPU` (timeout + 2 s) and `RLIMIT_FSIZE` (16 MB) are applied; `RLIMIT_AS` is deliberately left unbounded so valid submissions importing `numpy` (which maps large virtual address space for BLAS) are not broken, while BLAS thread env vars (`OPENBLAS_NUM_THREADS=1`, etc.) are pinned to 1.
- **Never raises:** `verify(task_id, code)` validates argument types, rejects unknown `task_id`s, and catches all exceptions, always returning `"PASS"` or `"FAIL"`.

### Input Handling, Determinism & Comparators
- **Input mutation:** None of the 20 problem statements forbid mutating input lists. Every test case passes a `copy.deepcopy` of its arguments to the submission so in-place mutation is permitted and cannot affect expected outputs or other test cases.
- **Determinism:** Every task combines all docstring examples, targeted edge cases, and deterministic randomized test cases generated with fixed `random.Random` seeds.
- **Type comparison:** Comparators enforce the exact return container/scalar types required by each specification while rejecting custom subclasses that could spoof `__eq__`. Because `numpy` is available in the grading environment, genuine NumPy scalar types (`np.int64`, `np.float64`, `np.bool_`, etc.) are accepted where the corresponding Python scalar is expected, while `bool` is strictly separated from `int`/`float` (`True`/`False` are rejected when `int`/`float` is required, and `0`/`1` are rejected when `bool` is required).

---

## Per-Task Decisions

### `P001` — `separate_paren_groups(paren_string: str) -> List[str]`
- **Valid input domain:** Strings consisting only of `'('`, `')'`, and ASCII space `' '` forming zero or more top-level balanced parenthesis groups (nesting depth <= 25, total length <= 500 so recursive solutions do not hit recursion limits).
- **Excluded / ambiguous inputs:** Unbalanced strings, non-parenthesis characters, and non-space whitespace (`\t`, `\n`) are excluded because the prompt guarantees balanced groups and specifies ignoring "spaces".
- **Edge cases tested:** Empty string `""` (`[]`), spaces-only `"   "` (`[]`), single group `"()"`, adjacent groups without spaces `"()()()"`, nested `")("` inside a group (`"(()())"`), leading/trailing/multiple spaces, deep nesting, and 50 randomized multi-group cases.
- **Output comparison:** Exact `list` of `str`.
- **Time limit:** 5.0 s.

### `P003` — `below_zero(operations: List[int]) -> bool`
- **Valid input domain:** Lists of integers (`int`, positive, zero, negative, including large 64-bit values), lengths `0..500` (small enough that valid $O(n^2)$ prefix-sum solutions still pass easily).
- **Excluded / ambiguous inputs:** Non-integer elements (signature specifies `List[int]`).
- **Edge cases tested:** Empty list (`False`), zeros only (`False`), touching zero without going negative (`[1, -1]` -> `False`), dipping below zero on first or last element, dipping mid-sequence and ending with a large positive balance, and 60 randomized walks (constructed to touch zero or dip-and-recover).
- **Output comparison:** Strict `bool` (or `np.bool_`); `0`/`1` integers are rejected.
- **Time limit:** 5.0 s.

### `P021` — `rescale_to_unit(numbers: List[float]) -> List[float]`
- **Valid input domain:** Lists of at least 2 finite `float` values with `min(numbers) < max(numbers)`, moderate magnitudes (`[-1e5, 1e5]`, span `>= 1e-4`) to avoid overflow or catastrophic cancellation.
- **Excluded / ambiguous inputs:** Lists with fewer than 2 elements (excluded by spec) and constant lists where `min == max` (mathematically impossible for any linear transform to map the same value to both `0` and `1`).
- **Edge cases tested:** Sorted, reverse-sorted, unsorted, 2-element, all-negative, mixed-sign, duplicate min/max values, non-terminating fractional outputs (`1/3`), small and large scales, and 50 randomized cases.
- **Output comparison:** `list` of finite real numbers (`int`/`float` or NumPy int/float, excluding `bool`), element-wise `math.isclose(..., rel_tol=1e-6, abs_tol=1e-6)` to accommodate algebraically equivalent floating-point formulations.
- **Time limit:** 5.0 s.

### `P044` — `change_base(x: int, base: int)`
- **Valid input domain:** Non-negative integers `x >= 0` (up to `10**12`, avoiding Python's `int` string-digit conversion limits) and integer bases `2 <= base <= 9` ("base numbers are less than 10").
- **Excluded / ambiguous inputs:** `base < 2` or `base >= 10` (invalid or disallowed by spec), and `x < 0` (sign representation is not mentioned in the spec or examples).
- **Edge cases tested:** `x = 0` for every base `2..9` (must return `'0'`, not `''`), `x = 1`, `x < base`, `x == base`, `x == base - 1`, powers of `base` and `base**k - 1`, asymmetric digit orders (catching reversed-digit bugs), large numbers, and 55 randomized cases.
- **Output comparison:** Exact `str`.
- **Time limit:** 5.0 s.

### `P045` — `triangle_area(a, h)`
- **Valid input domain:** Strictly positive real numbers (`a > 0`, `h > 0`), including `int`, `float`, and mixed `(int, float)` pairs.
- **Excluded / ambiguous inputs:** Zero or negative side lengths/heights (geometrically invalid triangles; valid implementations may reject them or compute `a * h / 2`).
- **Edge cases tested:** Odd integer product (`(5, 3)` -> `7.5`, catching `// 2`), even integer product, small/large ints, floats, mixed int/float, and 50 randomized cases.
- **Output comparison:** Finite real number (`int`/`float` or NumPy numeric, excluding `bool`), `math.isclose(..., rel_tol=1e-9, abs_tol=1e-9)`.
- **Time limit:** 5.0 s.

### `P049` — `modp(n: int, p: int)`
- **Valid input domain:** Non-negative integer exponents `n >= 0` (up to `50_000`) and positive integer moduli `p >= 1` (up to `10**9 + 7`). Keeping `n <= 50_000` tests well past 64-bit integer and IEEE-754 float overflow (`2**1024`) while still allowing clean $O(n)$ modular multiplication loops to finish in milliseconds.
- **Excluded / ambiguous inputs:** `n < 0` (non-integer $2^n$) and `p <= 0` (division by zero or sign-dependent modulo).
- **Edge cases tested:** `p = 1` including `(0, 1) -> 0` (any remainder mod 1 must be 0), `p = 2` and composite moduli `p` (catching invalid Fermat's Little Theorem assumptions), `n = 0`, `n = 1`, `n >= 1024` (catching `math.pow` / float overflow), and 50 randomized cases.
- **Output comparison:** Strict `int` (or NumPy integer, excluding `bool`).
- **Time limit:** 5.0 s.

### `P051` — `remove_vowels(text)`
- **Valid input domain:** ASCII strings containing letters, digits, punctuation, spaces, and whitespace (`\n`, `\t`, `\r`). Vowels are standard English ASCII vowels `a, e, i, o, u, A, E, I, O, U`; `'y'`/`'Y'` are consonants.
- **Excluded / ambiguous inputs:** Non-ASCII accented Unicode letters (e.g. `'é'`, `'ü'`), whose vowel treatment is unspecified.
- **Edge cases tested:** Empty string, all 10 vowels individually and combined, `'y'`/`'Y'` preservation, all consonants, digits/punctuation/newlines/tabs, case preservation, long strings, and 45 randomized ASCII strings.
- **Output comparison:** Exact `str`.
- **Time limit:** 5.0 s.

### `P068` — `pluck(arr)`
- **Valid input domain:** Lists of non-negative integers (`0 <= node.value <= 10**9`), length `0 <= len(arr) <= 10000` (including `[]` per Example 3 despite the `1 <= nodes.length` typo in Constraints).
- **Excluded / ambiguous inputs:** Negative integers (excluded by `0 <= node.value`) and lengths `> 10000`.
- **Edge cases tested:** Empty list `[]`, all-odd arrays, single element `[0]`/`[1]`/`[2]`, zero value (`0` is even and falsy), index `0` (falsy), duplicate smallest even values (smallest index tie-break), smallest even at start/end, large values `> 10000` (catching hardcoded sentinels), max-length `10000` arrays, and 50 randomized cases.
- **Output comparison:** Exact `list` of `int`s (not `tuple`).
- **Time limit:** 5.0 s.

### `P079` — `decimal_to_binary(decimal)`
- **Valid input domain:** Non-negative integers `decimal >= 0` (up to `2**50`).
- **Excluded / ambiguous inputs:** Negative integers (a `'-'` sign would violate `"Each character in the string will be '0' or '1'"`) and floats.
- **Edge cases tested:** `0` (`"db0db"`), `1..16`, non-palindromic binary numbers (catching reversed bits), powers of 2 and `2**k - 1`, large integers, and 45 randomized cases.
- **Output comparison:** Exact `str`.
- **Time limit:** 5.0 s.

### `P087` — `get_row(lst, x)`
- **Valid input domain:** Nested lists of integers (`List[List[int]]`, possibly empty or ragged with empty rows) and integer target `x`.
- **Excluded / ambiguous inputs:** Non-integer elements (including `bool`s).
- **Edge cases tested:** Empty outer list, all-empty rows, target absent, single element, multiple occurrences in one row (descending column sort), negative and zero targets, row/column indices `>= 10` (catching string-based sorting), ragged rows, and 55 randomized ragged matrices.
- **Output comparison:** Exact `list` of 2-element `tuple`s of `int`s (rejecting list-of-lists).
- **Time limit:** 5.0 s.

### `P091` — `is_bored(S)`
- **Valid input domain:** ASCII strings of well-formed sentences delimited by `'.'`, `'?'`, or `'!'` (with 0, 1, or 2 spaces after delimiters), where sentences starting with `"I"` have at least two words and no leading space before the first sentence.
- **Excluded / ambiguous inputs:** Leading whitespace before the very first sentence (`"  I love it"`), degenerate 1-word sentences (`"I."`, `"I"`), and punctuation attached directly to `"I"` (`"I'm"`, `"I, too"`), where reasonable tokenization strategies legitimately disagree. Every test case is verified against both `re.split(r'[.?!]', S)` + word-split and `re.split(r'[.?!]\s*', S)` + `startswith('I ')` to guarantee zero ambiguity.
- **Edge cases tested:** Empty string, no trailing delimiter, all three delimiters (`.`, `?`, `!`), words starting with `I` (`Is`, `In`, `Ice`, `II`), lowercase `i`, `I` in the middle or end of a sentence, non-sentence punctuation (`,`, `;`, `:`), consecutive delimiters (`?!`, `...`), 0 or multiple spaces after delimiters, and 50 randomized multi-sentence strings.
- **Output comparison:** Strict `int` (excluding `bool`).
- **Time limit:** 5.0 s.

### `P097` — `multiply(a, b)`
- **Valid input domain:** Arbitrary pairs of integers `(a, b)` (positive, zero, negative, single-digit, multi-digit, and large integers).
- **Edge cases tested:** All docstring examples, zeros and multiples of 10, negative inputs with non-5 unit digits (crucial because `-15 % 10 == 5` accidentally masks the Python `%` bug on the docstring example `(14, -15)`, whereas `(14, -12)` and `(-13, -14)` immediately catch `(a % 10) * (b % 10)`), large integers (`10**30`), and all 100 unit-digit pairs `(0..9, 0..9)` with mixed signs.
- **Output comparison:** Strict `int` (excluding `bool`).
- **Time limit:** 5.0 s.

### `P108` — `count_nums(arr)`
- **Valid input domain:** Lists of integers (`int`, positive, zero, negative, multi-digit).
- **Edge cases tested:** Empty list, zeros (`0` has sum `0`, not `> 0`), negative numbers with digit sum `== 0` (`-11`, `-101`, `-321`, `-9111111111`, catching `>= 0`), negative numbers with digit sum `> 0` (`-12`, `-123`, `-102`, `-999`), asymmetric negatives (`-12` vs `-21`, catching negating the last digit instead of the first digit), and 55 randomized arrays.
- **Output comparison:** Strict `int` (excluding `bool`).
- **Time limit:** 5.0 s.

### `P117` — `select_words(s, n)`
- **Valid input domain:** Empty string `""` or single-space-separated words containing only ASCII letters (`a-z`, `A-Z`), with non-negative integer `n >= 0`. `'y'` and `'Y'` are consonants (confirmed by `"Mary"` having 3 consonants in the docstring).
- **Excluded / ambiguous inputs:** Digits, punctuation, non-ASCII letters (excluded by spec), negative `n`, and leading/trailing/multiple spaces (avoids ambiguity between `s.split()` and `s.split(" ")` on non-empty strings).
- **Edge cases tested:** Empty string with `n = 0, 1, 4`, `n = 0` matching vowel-only words (`"a"`, `"a e i o u A E I O U"`), uppercase and mixed-case vowels/consonants, `'y'`/`'Y'` words (`"rhythm"`, `"MYTH"`, `"yellow"`), duplicate words and order preservation, `n` exceeding max word length, and 50 randomized cases.
- **Output comparison:** Exact `list` of `str` (preserving original word casing and order).
- **Time limit:** 5.0 s.

### `P122` — `add_elements(arr, k)`
- **Valid input domain:** Non-empty lists of integers with `1 <= len(arr) <= 100` and `1 <= k <= len(arr)` (matching Constraints 1 and 2). An integer has "at most two digits" iff `-99 <= x <= 99` (`abs(x) < 100`); the minus sign is a sign, not a digit.
- **Excluded / ambiguous inputs:** Empty arrays, `len(arr) > 100`, `k < 1`, or `k > len(arr)` (violate stated constraints).
- **Edge cases tested:** `k = 1`, `k = len(arr)`, `len(arr) = 100`, exact boundaries `-100, -99, -10, -9, 0, 9, 10, 99, 100`, negative 2-digit numbers (`-12`, `-99`, catching `len(str(x)) <= 2`), negative 3-digit numbers (`-100`, `-500`, catching `x < 100`), qualifying elements appearing after index `k - 1` (catching off-by-one or ignoring `k`), and 60 randomized cases.
- **Output comparison:** Strict `int` (excluding `bool`).
- **Time limit:** 5.0 s.

### `P129` — `minPath(grid, k)`
- **Valid input domain:** `N x N` grids (`2 <= N <= 7`) containing every integer in `[1, N*N]` exactly once, and positive integers `1 <= k <= 12`. Sizes are chosen so polynomial DP (`O(k * N^2)`), pruned search, and the direct optimal-walk characterization (`[1, m, 1, m, ...]`, where `m` is the smallest orthogonal neighbor of `1`) all run well under 0.1 s.
- **Excluded / ambiguous inputs:** `N < 2`, non-square grids, non-permutations of `1..N*N`, and `k <= 0`.
- **Edge cases tested:** `k = 1` (`[1]`), `2x2` grids with `1` in all 4 corners and `2` placed diagonally (catching diagonal-move bugs and no-revisit bugs), wrap-around negative-index traps on corners and edges (`grid[i-1][j]` wrapping to bottom/right), min-sum vs lexicographical-min traps (`[1, 8, 1]` beats `[2, 3, 2]` lexicographically despite larger sum), `5x5` grid with `1` surrounded by `22..25` (catching small hardcoded sentinels), and 40 randomized grids.
- **Output comparison:** Exact `list` of `int`s.
- **Time limit:** 8.0 s.

### `P140` — `fix_spaces(text)`
- **Valid input domain:** ASCII strings containing printable characters and runs of ASCII space `' '` of arbitrary length (`0, 1, 2, 3, 4, 5, 6+`). Runs of 1 space become `"_"`, runs of 2 spaces become `"__"`, and runs of 3 or more spaces (`> 2`) become a single `"-"`.
- **Excluded / ambiguous inputs:** Tabs/newlines (`\t`, `\n`), as the spec specifies "spaces".
- **Edge cases tested:** Empty string, spaces-only strings of lengths `1..6`, leading/middle/trailing runs of `1..6` spaces (explicitly catching the trailing 2-space bug `"a  " -> "a_"` and iterative `.replace("   ", "-")` bugs on 4–6 spaces), pre-existing `'_'` and `'-'` characters (`"a___b"`, `"a__ b"`, catching post-underscore-replacement bugs), and 55 randomized strings.
- **Output comparison:** Exact `str`.
- **Time limit:** 5.0 s.

### `P142` — `sum_squares(lst)`
- **Valid input domain:** Lists of integers (`int`, positive, zero, negative), lengths `0..60`.
- **Edge cases tested:** Empty list (`0`), single element at index 0 (`[2] -> 4`, `[-2] -> 4`, verifying index 0 is squared, not cubed or unchanged), values vs indices (`[2, 3, 4]`), indices divisible by both 3 and 4 (`0, 12, 24`, catching wrong `if/elif` order or applying both operations), negative entries at every index residue mod 12, large integers, and 50 randomized lists.
- **Output comparison:** Strict `int` (excluding `bool`).
- **Time limit:** 5.0 s.

### `P148` — `bf(planet1, planet2)`
- **Valid input domain:** Pairs of strings `(planet1, planet2)`, covering all 64 ordered pairs of the 8 valid planet names (`Mercury`, `Venus`, `Earth`, `Mars`, `Jupiter`, `Saturn`, `Uranus`, `Neptune`) plus clearly invalid planet-name strings (`"Pluto"`, `"Sun"`, `"Moon"`, `"Makemake"`, `""`, `"Neptun"`, `"Mercury "`, `" Earth"`, etc.).
- **Excluded / ambiguous inputs:** Non-string inputs (spec states "takes two planet names as strings") and case-only variants of valid names (e.g., `"earth"`), which could be interpreted ambiguously if a solution normalizes casing.
- **Edge cases tested:** Exhaustive 64 valid pairs (including same planet, adjacent planets, 1-planet result verifying 1-tuple `("Venus",)` rather than `str`, reversed order verifying ascending proximity-to-Sun sort, and full span), plus 18 invalid-name pairs testing first-invalid, second-invalid, and both-invalid.
- **Output comparison:** Exact `tuple` of `str` (rejecting `list` and bare `str`).
- **Time limit:** 5.0 s.

### `P150` — `x_or_y(n, x, y)`
- **Valid input domain:** Integer `n` (including negative integers, `0`, `1`, primes, and composites up to `65537`, small enough that valid $O(n)$ trial division passes quickly) and arbitrary values `x, y` (integers, falsy values `0`/`False`/`""`/`None`, strings, floats, equal values `x == y`).
- **Excluded / ambiguous inputs:** Non-integer `n`, and very large `n` (e.g. `10**12`) that would unfairly time out valid $O(n)$ primality loops since no complexity bound is stated.
- **Edge cases tested:** Negative `n` (`-100, -7, -2, -1`), `0`, `1` (all non-prime -> `y`), `2` (only even prime -> `x`), squares of primes (`4, 9, 25, 49, 121, 169, ..., 1681`, catching `range(2, int(n**0.5))` off-by-one), semiprimes, base-2 Fermat pseudoprimes and Carmichael numbers (`341, 561, 1105, 1729, 2047, 2821`), primes up to `65537`, falsy `x`/`y` (catching `(is_prime(n) and x) or y` bugs), and 40 randomized cases.
- **Output comparison:** Exact value and type equality (`cmp_exact_value`), preserving `None`, `bool`, `int`, `float`, `str`.
- **Time limit:** 5.0 s.
