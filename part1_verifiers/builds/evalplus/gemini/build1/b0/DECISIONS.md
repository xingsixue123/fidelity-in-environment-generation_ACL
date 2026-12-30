# Grader Design Decisions (`verifier.py`)

This document records the architecture, isolation policy, comparison rules, and per-task input/output/edge-case decisions for all 20 tasks in this batch.

---

## Global Grading Policy

### Subprocess Isolation & Safety
- **Process isolation**: Every `verify(task_id, code)` call spawns a fresh child subprocess (`sys.executable`) running `verifier.py` in `--worker` mode. Untrusted code is never compiled or executed in the grader process.
- **Clean working directory & scrubbed environment**: The worker runs with `cwd` set to a fresh empty scratch subdirectory inside a `tempfile.TemporaryDirectory` (cleaned up immediately after the call). `stdin`, `stdout`, and `stderr` are attached to `subprocess.DEVNULL` (and Python-level `sys.stdout`/`sys.stderr` are also redirected to `os.devnull`) so `input()` raises `EOFError` immediately and `print()` cannot block pipes or corrupt verdicts. The grader directory is removed from `sys.path` and `sys.argv` is reset to `["submission.py"]` before executing the submission.
- **Unforgeable verdict channel**: The parent creates a private anonymous pipe (`os.pipe()`) and passes the write descriptor via `pass_fds` together with a fresh 128-bit random nonce. The worker writes `PASS:<nonce>\n` to the pipe *only* after compiling the code, locating the callable target function, and passing every test case. Printing `"PASS"`, calling `sys.exit(0)`, or calling `os._exit(0)` results in `"FAIL"`.
- **Module execution semantics**: Submission source is compiled with `compile(source, "<submission>", "exec", dont_inherit=True)` and executed in a fresh dict `{"__name__": "__submission__"}`, so helper functions, imports, module globals, and `from __future__ import ...` work normally, while `if __name__ == "__main__":` blocks are not triggered.
- **Positional invocation & mutation safety**: The target function is invoked with positional arguments (allowing valid parameter renames). Each call receives a fresh `copy.deepcopy` of the arguments so in-place mutations do not affect subsequent tests or reference checks. All test cases for a task run sequentially in the same worker process so buggy mutable default arguments or unreset module globals are caught.
- **Timeouts & resource limits**:
  - Wall-clock timeout: **8.0 seconds** per `verify()` call (well below the ~30 s ceiling; normal valid solutions finish in ~0.05–0.2 s).
  - Process group cleanup: The worker runs in its own session (`start_new_session=True`), and `os.killpg(proc.pid, signal.SIGKILL)` is sent on timeout and cleanup so spawned child processes cannot hang or leak.
  - Inside the worker, `RLIMIT_AS` is capped at **4 GiB**, `RLIMIT_CPU` at **12 s**, and `RLIMIT_FSIZE` at **10 MiB** (clamped to existing hard limits). BLAS thread-count environment variables (`OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS`, `MKL_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, `NUMEXPR_NUM_THREADS`) are set to `1` so submissions importing `numpy` stay fast and lightweight in virtual memory.
- **Error handling**: `verify(task_id, code)` validates input types (`task_id` in known tasks, non-empty `str` `code` without NUL bytes) and catches exceptions so it never raises, returning strictly `"PASS"` or `"FAIL"`.

### Output Comparison Rules
- **Type-aware checking (stdlib + `numpy` scalar compatible)**:
  - Booleans accept Python `bool` and `numpy.bool_`; integers like `0`/`1` are rejected when a boolean is required.
  - Integers accept Python `int` (excluding `bool`) and `numpy` `numbers.Integral` scalars; floats like `3.0` and booleans like `True` are rejected.
  - Real/float outputs (`P021`, `P045`) accept finite `int`, `float`, and `numpy` real scalars (excluding `bool`), rejecting `NaN`/`inf`, compared using `math.isclose(..., rel_tol=1e-6, abs_tol=1e-6)`.
  - Strings require `isinstance(actual, str)` with exact equality.
  - Container types (`list`, `tuple`) must match the exact required container type (e.g., returning a `list` where a `tuple` is specified fails, and returning a `numpy.ndarray` where `List[float]` is specified fails).
- **Integer magnitudes**: Where not otherwise specified, numeric inputs stay comfortably within signed 64-bit integer range so valid `numpy`-based implementations do not suffer unintended int64 overflow.

---

## Per-Task Decisions

### `P001` — `separate_paren_groups(paren_string: str) -> List[str]`
- **Valid inputs**: Non-empty strings consisting of balanced, non-overlapping top-level groups of `(` and `)`, with arbitrary ASCII spaces `' '` (none, single, multiple, leading, trailing, internal). Includes single-group, multi-group, adjacent (no spaces), deeply nested, and a 80-group stress test (nesting depth capped at 15 so valid recursive implementations do not hit Python's recursion limit).
- **Excluded / ambiguous inputs**: Empty/space-only strings (the prompt specifies "a string containing multiple groups of nested parentheses"), non-space whitespace (`\t`, `\n` — prompt specifies "spaces"), unbalanced parentheses, and non-paren characters.
- **Output comparison**: Exact `list` of `str`.
- **Timeout**: 8.0 s.

### `P003` — `below_zero(operations: List[int]) -> bool`
- **Valid inputs**: Lists of integers (positive, negative, zero), including `[]` (starting balance is 0, never falls below 0 -> `False`), exact-zero touches (`False`), early dip followed by recovery (`True`), dip on first or last element (`True`), large integers within int64, and 5,000-element stress lists.
- **Excluded / ambiguous inputs**: Floats and non-integer inputs (`List[int]` is annotated).
- **Output comparison**: Strict boolean (`bool` or `numpy.bool_`; rejects `0`/`1`).
- **Timeout**: 8.0 s.

### `P021` — `rescale_to_unit(numbers: List[float]) -> List[float]`
- **Valid inputs**: Lists of floats with `len(numbers) >= 2` and `min(numbers) < max(numbers)`, including 2-element lists, descending/unsorted inputs, duplicates of min/max, negative/mixed values, shifted positive ranges (catching `x / max` bugs), small/large scales (`1e-5` to `1e5`), and a 1,000-element list.
- **Excluded / ambiguous inputs**: Lists with fewer than 2 elements (excluded by prompt) and all-equal lists where `min == max` (no linear transform can map the same value to both 0 and 1, causing division by zero in standard formulas).
- **Output comparison**: `list` of finite real numbers matching expected element-wise with `math.isclose(rel_tol=1e-6, abs_tol=1e-6)`.
- **Timeout**: 8.0 s.

### `P044` — `change_base(x: int, base: int)`
- **Valid inputs**: Non-negative integers `x >= 0` (up to `9**12 - 1`) and every integer base `2 <= base <= 9`. Explicitly tests `x = 0` (expected `'0'`, catching loops that return `''`), `x = 1`, `x < base`, `x == base`, `base**k` and `base**k - 1`, and asymmetric digit orders (catching missing reversal).
- **Excluded / ambiguous inputs**: Negative `x` (formatting convention for negative base conversion is unspecified), and bases `< 2` or `>= 10` (prompt states "base numbers are less than 10").
- **Output comparison**: Exact `str` (rejects `int`).
- **Timeout**: 8.0 s.

### `P045` — `triangle_area(a, h)`
- **Valid inputs**: Strictly positive integers and floats (`a > 0`, `h > 0`), including odd*odd integer pairs (catching floor division `// 2`), asymmetric pairs, small/large values, and mixed int/float inputs.
- **Excluded / ambiguous inputs**: Zero or negative side/height (not valid positive triangle dimensions).
- **Output comparison**: Finite real number (accepting `int` or `float`, e.g., `2` or `2.0` for `(2, 2)`, rejecting `bool`) with `math.isclose(rel_tol=1e-6, abs_tol=1e-6)`.
- **Timeout**: 8.0 s.

### `P049` — `modp(n: int, p: int)`
- **Valid inputs**: `n >= 0` (including `n = 0` per doctest) and `p >= 2` (both prime and composite/even moduli, catching invalid Fermat's Little Theorem assumptions). Tests numeric precision/overflow boundaries (`n = 31, 32, 53, 54, 62, 63, 64, 1023, 1024, 1101`) up to `n = 50,000` (catches float precision/overflow and int64 overflow while allowing both `O(log n)` exponentiation and valid `O(n)` modular-doubling loops).
- **Excluded / ambiguous inputs**: `n < 0`, `p <= 0`, and degenerate `p = 1` (for `(0, 1)`, standard base cases like `if n == 0: return 1` / `ret = 1` return `1` instead of `0`, and modulo 1 is degenerate for `modp`).
- **Output comparison**: Exact `int`.
- **Timeout**: 8.0 s.

### `P051` — `remove_vowels(text)`
- **Valid inputs**: ASCII strings including `""`, all lowercase and uppercase vowels (`a, e, i, o, u, A, E, I, O, U`), every ASCII consonant including `'y'` and `'Y'` (treated as non-vowels per standard English programming convention, consistent with `P117`), mixed case, digits, punctuation, spaces, tabs, newlines (`\n` is in the doctest), and a 2,000-char string.
- **Excluded / ambiguous inputs**: Non-ASCII accented Unicode characters (ambiguous vowel membership).
- **Output comparison**: Exact `str`.
- **Timeout**: 8.0 s.

### `P068` — `pluck(arr)`
- **Valid inputs**: Lists of non-negative integers (`val >= 0`) with `0 <= len(arr) <= 10000` (empty list `[] -> []` is explicitly required by Example 3 and the prose, overriding the `1 <= nodes.length` typo in Constraints). Tests all-odd lists, falsy `0` values, duplicate minimum even values (tie-breaking by smallest index), odd values smaller than the minimum even, large values (`10**9`, catching hardcoded sentinels), and a 10,000-element stress test.
- **Excluded / ambiguous inputs**: Negative values (disallowed by `0 <= node.value`) and lengths `> 10000`.
- **Output comparison**: Exact `list` of `int` (rejects tuples).
- **Timeout**: 8.0 s.

### `P079` — `decimal_to_binary(decimal)`
- **Valid inputs**: Non-negative integers `decimal >= 0` (including `0 -> "db0db"`), small values, asymmetric bit patterns (catching unreversed bits), powers of 2 and `2**k - 1`, and large integers up to `2**50 - 1`.
- **Excluded / ambiguous inputs**: Negative integers and floats (incompatible with "Each character in the string will be '0' or '1'").
- **Output comparison**: Exact `str`.
- **Timeout**: 8.0 s.

### `P087` — `get_row(lst, x)`
- **Valid inputs**: Ragged 2D lists of integers (including `[]`, empty inner rows `[[], [], []]`, varying row lengths, duplicate hits in a row, negative and zero targets `x`). Verifies primary ascending sort by row and secondary descending sort by column (including cases where global column-descending differs from per-row column-descending).
- **Excluded / ambiguous inputs**: Non-integer elements (e.g., booleans or floats).
- **Output comparison**: Exact `list` of 2-element `tuple`s of `int`s (rejects list of lists).
- **Timeout**: 8.0 s.

### `P091` — `is_bored(S)`
- **Valid inputs**: `""` and well-formed multi-sentence English strings delimited by `.`, `?`, or `!`, testing all three delimiters, words starting with `"I"` that are not `"I"` (`"Is"`, `"It"`, `"In"`, `"Into"`, `"Interesting"`, `"Ice"`, `"Indeed"`), lowercase `"i"`, mid-sentence `"I"`, multiple `"I"` in one sentence, non-delimiter punctuation (`,`, `;`, `:`), and presence/absence of trailing punctuation.
- **Excluded / ambiguous inputs**: Standalone single-word `"I."` sentences, leading whitespace at the very start of `S`, apostrophe contractions like `"I'm"` (where whitespace-splitting and `\bI\b` regex tokenizers disagree), punctuation directly attached to `"I"` (e.g., `"I, ..."`), and consecutive delimiters (`"..."`, `"?!"`). All generated test cases are verified to produce identical results across word-split, prefix-slice (`s[0:2] == 'I '`), and `\bI\b` regex approaches.
- **Output comparison**: Exact `int`.
- **Timeout**: 8.0 s.

### `P097` — `multiply(a, b)`
- **Valid inputs**: Positive, negative, and zero integers (single-digit, multi-digit, and large integers within int64). Specifically includes negative integers whose unit digits are not `0` or `5` and not complementary mod 10 (e.g., `(14, -12)`, `(-13, 14)`, `(-12, -13)`), catching raw Python `% 10` without `abs()`.
- **Excluded / ambiguous inputs**: Non-integers.
- **Output comparison**: Exact `int`.
- **Timeout**: 8.0 s.

### `P108` — `count_nums(arr)`
- **Valid inputs**: Lists of positive, negative, and zero integers, including `[]`, `[0]`, negatives with signed digit sum `< 0`, `== 0` (`-11`, `-101`, `-523`), and `> 0` (`-12`, `-102`, `-123`), and asymmetric pairs (`-12` vs `-21`) catching negation of the units digit instead of the leading digit.
- **Excluded / ambiguous inputs**: Non-integers.
- **Output comparison**: Exact `int`.
- **Timeout**: 8.0 s.

### `P117` — `select_words(s, n)`
- **Valid inputs**: Empty string `""` (tested with `n = 4, 1, 0` -> `[]`, catching `"".split(" ")` returning `[""]`) and single-space-separated strings of ASCII letters (mixed case) with `n >= 1`. Explicitly tests uppercase vowels (`A, E, I, O, U`), `'y'`/`'Y'` as consonants (consistent with Example 2 `"Mary"` -> 3 consonants), exact consonant count `== n`, original case preservation, duplicate preservation, and original word order.
- **Excluded / ambiguous inputs**: Non-letter/non-space characters (excluded by prompt), multiple consecutive/leading/trailing spaces (avoids penalizing valid `if not s: return []` + `s.split(" ")` implementations), and `n = 0` on non-empty strings (avoids the mathematical ambiguity of whether `0` is a "natural number").
- **Output comparison**: Exact `list` of `str`.
- **Timeout**: 8.0 s.

### `P122` — `add_elements(arr, k)`
- **Valid inputs**: Non-empty integer lists with `1 <= len(arr) <= 100` and `1 <= k <= len(arr)`, testing `k = 1`, `k = len(arr)`, mid-array `k`, off-by-one boundary around `arr[k-1]`/`arr[k]`, and digit-count boundaries `-1000, -100, -99, -10, -9, -1, 0, 1, 9, 10, 99, 100, 1000`. Negative two-digit integers (`-99..-10`) have two digits (`-` is a sign, not a digit) and are included (`-99 <= x <= 99`), catching both `x < 100` (fails on `-100`) and `len(str(x)) <= 2` (fails on `-99..-10`).
- **Excluded / ambiguous inputs**: Empty `arr`, `len(arr) > 100`, `k < 1`, or `k > len(arr)` (all excluded by Constraints).
- **Output comparison**: Exact `int`.
- **Timeout**: 8.0 s.

### `P129` — `minPath(grid, k)`
- **Valid inputs**: `N x N` grids (`2 <= N <= 8`) containing every integer in `[1, N*N]` exactly once, and positive integers `k >= 1` (up to `k = 12` for `N = 2`, `k <= 7` for larger `N` so valid DP/BFS/pruned-DFS solutions finish well within timeout in addition to the `O(N^2 + k)` `[1, m, 1, m, ...]` solution). Tests cell `1` in all 4 corners, all 4 edges, and interior (with minimum neighbor in each of the 4 orthogonal directions), diagonal-move traps, negative-index wrap-around traps, min-sum vs min-lex traps, min neighbor equal to `N*N - 1`, and `k > N*N` (requiring cell revisits).
- **Excluded / ambiguous inputs**: `N < 2`, non-square grids, grids missing or duplicating values in `1..N*N`, or `k <= 0`.
- **Output comparison**: Exact `list` of `int`.
- **Timeout**: 8.0 s.

### `P140` — `fix_spaces(text)`
- **Valid inputs**: ASCII strings containing regular spaces `' '` (empty string, runs of 1, 2, 3, 4, 5, 6 spaces at start, middle, and end — including trailing 2 spaces `"a  " -> "a__"` and `"  " -> "__"`), mixed space runs, and strings with pre-existing underscores/hyphens (`"a___b"`, `"a__ b"`, `"a_  b"`, catching solutions that replace spaces with `_` first and then collapse `___` into `-`).
- **Excluded / ambiguous inputs**: Non-space whitespace (`\t`, `\n` — prompt specifies "spaces").
- **Output comparison**: Exact `str`.
- **Timeout**: 8.0 s.

### `P142` — `sum_squares(lst)`
- **Valid inputs**: Lists of integers (including `[]`, single element `[3]`, negative values, values that are multiples of 3 or 4 at non-multiple indices, and lists of length >= 25 exercising indices `0`, `12`, and `24` — multiples of both 3 and 4, which must be squared and not cubed or double-counted — with values other than `0` and `1`).
- **Excluded / ambiguous inputs**: Non-integer elements.
- **Output comparison**: Exact `int`.
- **Timeout**: 8.0 s.

### `P148` — `bf(planet1, planet2)`
- **Valid inputs**: All 64 ordered pairs of the 8 valid planet names (covering forward, reversed, identical, adjacent, 1-planet-between, and full-span pairs) plus unambiguously invalid names (`"Pluto"`, `"Makemake"`, `"Sun"`, `"Moon"`, `""`, `"Mars2"`, `"Krypton"`).
- **Excluded / ambiguous inputs**: Lowercase/mixed-case planet names (e.g., `"earth"`) and whitespace-padded names (e.g., `"Earth "`), where reasonable case-sensitive and case-insensitive implementations could disagree.
- **Output comparison**: Exact `tuple` of `str` (rejects `list` and bare `str` for single-element tuples).
- **Timeout**: 8.0 s.

### `P150` — `x_or_y(n, x, y)`
- **Valid inputs**: Integer `n` covering primes (`2, 3, 5, 7, ..., 7919`), small composites, prime squares (`4, 9, 25, 49, 121, 169, 289, 361, 7921` — catching `sqrt` / `n//2` off-by-one bugs), semiprimes and Fermat pseudoprimes / Carmichael numbers (`91, 341, 561, 1105, 1729`), and non-primes `<= 1` (`1, 0, -1, -2, -7, -17`). Keeps `n <= 7921` so both `O(sqrt(n))` and `O(n)` trial division run in milliseconds. Includes `x = 0` on primes (catching `is_prime and x or y` falsy bugs) and `(1, 0)` (catching `bool` returns).
- **Excluded / ambiguous inputs**: Non-integer `n`.
- **Output comparison**: Exact value and type match (`_eq_exact_value`, rejecting `bool` when `int` is expected).
- **Timeout**: 8.0 s.
