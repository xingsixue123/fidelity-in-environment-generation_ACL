# Hidden Grader Design Decisions

This document records the execution model, valid input domains, avoided ambiguities, output comparison rules, and timeouts implemented in `verifier.py` for all 20 tasks.

---

## 1. Global Execution & Sandbox Design

- **Subprocess isolation**: Each `verify(task_id, code)` call spawns a fresh child process using `sys.executable` with `start_new_session=True`, inside an isolated temporary working directory (`tempfile.TemporaryDirectory`), and with `stdout`/`stderr` redirected to `os.devnull`. Submitted code is never executed inside the grader process.
- **Authenticated private IPC**: The parent passes the task ID, source text, and a random 128-bit per-call nonce over `stdin`. The child marks its private verdict pipe (`result_fd`) non-inheritable (`os.set_inheritable(fd, False)`), strips the grader's directory from `sys.path`, redirects `sys.stdin`/`sys.stdout`/`sys.stderr`, compiles and runs the submission inside a dedicated module namespace (`__name__ == "__submission__"`, with a shallow copy of `builtins.__dict__`), and only writes the JSON verdict containing the nonce to `result_fd` if every test passes. This prevents `print("PASS")`, `sys.exit(0)`, or `os._exit(0)` from spoofing a pass, and keeps `if __name__ == "__main__":` blocks from running.
- **Timeouts & cleanup**: Every task has a wall-clock timeout between `6.0 s` and `10.0 s` (well below the ~30 s ceiling, while generous enough for slow-but-correct implementations). The child also sets `RLIMIT_CPU`, `RLIMIT_FSIZE` (16 MiB), and `RLIMIT_CORE` (0), and configures BLAS/OpenMP single-threading (`OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, etc.) so `numpy`-using submissions do not oversubscribe threads. `RLIMIT_AS` is intentionally left uncapped because OpenBLAS/MKL reserves large virtual address regions on import. After `communicate()` finishes or times out, the entire child process group is killed via `os.killpg(..., SIGKILL)` and reaped.
- **Input immutability**: Test arguments are deep-copied (`copy.deepcopy`) before each function call so in-place mutations cannot affect subsequent checks.
- **No exceptions raised**: Invalid `task_id`, non-string or empty `code`, NUL bytes, oversized source (>5 MiB), syntax errors, missing/non-callable target functions, runtime exceptions, `BaseException` (`SystemExit`, `RecursionError`, `MemoryError`), or hangs all cleanly return `"FAIL"`.
- **Numeric & container comparison rules**:
  - Integer checks accept Python `int` and `numbers.Integral` (e.g., `numpy.int64`) while strictly rejecting `bool` / `numpy.bool_` and floats.
  - Boolean checks accept Python `bool` and `numpy.bool_` while rejecting integers (`0`/`1`).
  - Real/float checks accept finite `numbers.Real` (excluding `bool`) compared via `math.isclose`.
  - Container types (`list`, `tuple`, `str`) are checked strictly against the specification (e.g., `tuple` is not accepted where `list` is required, and a bare `str` is rejected where a 1-tuple is required).

---

## 2. Per-Task Decisions

### P001 — `separate_paren_groups(paren_string: str) -> List[str]`
- **Valid inputs**: Balanced groups of `(` and `)` with optional ASCII spaces (`' '`) anywhere (leading, trailing, internal, multiple spaces, or zero spaces between adjacent groups), plus `""` and `"   "` (returning `[]`). Includes deep nesting (depth 30), nested siblings inside one outer group (`((()())(()()))`), 100 groups, and 25 seeded-random balanced strings.
- **Avoided ambiguities**: Unbalanced parentheses, non-parenthesis/non-space characters, and non-ASCII-space whitespace (`\t`, `\n`), because the docstring specifies balanced groups and ignoring spaces (`replace(' ', '')` vs `isspace()`).
- **Output comparison**: Exact `list` of `str`.
- **Timeout**: `6.0 s`.

### P003 — `below_zero(operations: List[int]) -> bool`
- **Valid inputs**: Lists of `int`s including `[]`, `[0]`, sequences hitting balance `0` exactly (must return `False`), negative operations that keep balance `>= 0`, dips to `-1` followed by recovery to `>= 0`, dips on the first or last element, large integers (`10**12`), length 5,000 lists, and 25 seeded-random sequences.
- **Avoided ambiguities**: Non-integer inputs (signature specifies `List[int]`).
- **Output comparison**: Exact `bool` (`isinstance`/`numpy.bool_`, rejecting `0`/`1`).
- **Timeout**: `6.0 s`.

### P021 — `rescale_to_unit(numbers: List[float]) -> List[float]`
- **Valid inputs**: Lists of `float`s of length `>= 2` with `min(numbers) < max(numbers)`. Covers length 2 (ascending and descending), unsorted lists, all-negative and mixed-sign ranges, positive ranges with `min > 0`, duplicate min/max values, small and large shifted ranges (`1e-5`, `1e6`), length 500 list, and 25 seeded-random lists.
- **Avoided ambiguities**: Lists of length `< 2` (violates "at least two elements"), constant lists where `min == max` (mathematically impossible to map the same value to both `0` and `1` / division by zero), and `nan`/`inf`/overflowing extremes.
- **Output comparison**: `list` of finite `numbers.Real` (non-`bool`), same length, element-wise `math.isclose(..., rel_tol=1e-6, abs_tol=1e-6)` to allow benign floating-point reordering or float32 rounding.
- **Timeout**: `6.0 s`.

### P044 — `change_base(x: int, base: int)`
- **Valid inputs**: Non-negative integers `x >= 0` (including `x = 0`, which unambiguously converts to `'0'` in every base) and integer bases `2 <= base <= 9` ("base numbers are less than 10"). Covers all bases `2..9`, `0`, `1`, `base - 1`, `base`, `base**2 - 1`, `base**2`, asymmetric digit strings, large integers (`10**15 + 7`), and 30 seeded-random cases.
- **Avoided ambiguities**: Negative `x` (sign representation is unspecified in the docstring) and `base < 2` or `base >= 10` (invalid positional base or violates `< 10`).
- **Output comparison**: Exact `str`.
- **Timeout**: `6.0 s`.

### P045 — `triangle_area(a, h)`
- **Valid inputs**: Strictly positive integers and finite positive floats (`a > 0`, `h > 0`), including odd products (`5, 3` -> `7.5`), fractional floats (`0.1, 0.2`, `3.33, 2.77`), asymmetric `(a, h)` vs `(h, a)`, small (`1e-4`) and large (`1e6`) values, and 25 seeded-random pairs.
- **Avoided ambiguities**: Non-positive `a <= 0` or `h <= 0` (degenerate or impossible geometric side/height; valid solutions may raise on non-positive inputs).
- **Output comparison**: Finite `numbers.Real` (non-`bool`) matching `(a * h) / 2.0` with `math.isclose(..., rel_tol=1e-6, abs_tol=1e-12)`.
- **Timeout**: `6.0 s`.

### P049 — `modp(n: int, p: int)`
- **Valid inputs**: Non-negative integer exponents `n >= 0` and positive integer moduli `p >= 1`, including `p = 1` (`2^n mod 1 == 0`, including `n = 0`), `p = 2`, composite and even moduli (catching incorrect Fermat's Little Theorem assumptions), bit-width/float64 boundaries (`31, 32, 53, 63, 64, 1024, 1025, 2048`), large `n` up to `300,000`, and 25 seeded-random pairs.
- **Avoided ambiguities**: `n < 0` (modular inverse is unspecified and undefined for even `p`), `p <= 0` (division by zero or negative-modulus sign convention), and gigantic `n` such as `10**9` (since the docstring warns about numerics rather than requiring `O(log n)` time, keeping `n <= 300,000` rejects float/fixed-width numeric overflow while allowing both `O(log n)` and `O(n)` modular loops).
- **Output comparison**: Exact integer (`numbers.Integral`, non-`bool`).
- **Timeout**: `10.0 s`.

### P051 — `remove_vowels(text)`
- **Valid inputs**: ASCII strings containing lowercase and uppercase letters, digits, spaces, punctuation, tabs, and newlines (including `""`, every individual vowel in both cases `a,e,i,o,u,A,E,I,O,U`, full alphabets confirming `y`/`Y` are preserved as consonants, length 5,000 string, and 20 seeded-random strings).
- **Avoided ambiguities**: Non-ASCII accented Unicode letters (e.g., `é`, `ü`), where ASCII-only vowel sets are standard and accented handling is unspecified.
- **Output comparison**: Exact `str`.
- **Timeout**: `6.0 s`.

### P068 — `pluck(arr)`
- **Valid inputs**: Lists of non-negative integers (`>= 0`) with `0 <= len(arr) <= 10000` (including `[]` per Example 3 and prose). Tests all-odd lists, single elements, multiple `0`s (smallest even value and falsy in Python), ties selecting smallest index, smallest even at index `0` and last index, very large even integers (`> 10**15`, catching hardcoded upper-bound initializers), length 10,000 arrays, and 25 seeded-random lists.
- **Avoided ambiguities**: Negative node values (violates `0 <= node.value`) and lengths `> 10000` (violates constraint).
- **Output comparison**: Exact `list` of `int`s (`[]` or `[val, idx]`, rejecting tuples and bools).
- **Timeout**: `10.0 s`.

### P079 — `decimal_to_binary(decimal)`
- **Valid inputs**: Non-negative integers `decimal >= 0`, including `0` (`"db0db"`), `1`, powers of 2, `2^k - 1`, asymmetric bit patterns (catching reversed bits), large integers up to `2**64 - 1`, and 25 seeded-random values.
- **Avoided ambiguities**: Negative integers (docstring states every binary character is `'0'` or `'1'`, with no minus sign) and floats.
- **Output comparison**: Exact `str`.
- **Timeout**: `6.0 s`.

### P087 — `get_row(lst, x)`
- **Valid inputs**: Jagged 2D lists of integers (including `[]`, empty inner rows `[]`, single-row multi-matches, all-zero/negative targets, rows/columns with indices `>= 10`, and 20 seeded-random jagged arrays) and integer `x`.
- **Avoided ambiguities**: Non-integer elements or non-list containers.
- **Output comparison**: Exact `list` of 2-`tuple`s `(row, col)` of integers (rejecting lists of lists), sorted ascending by row and descending by column within each row.
- **Timeout**: `6.0 s`.

### P091 — `is_bored(S)`
- **Valid inputs**: Strings of alphabetic words and ASCII spaces with sentences delimited by `.`, `?`, or `!`. Covers `""`, delimiter-only strings, all three delimiters, trailing sentences without delimiters, consecutive delimiters, missing or multiple spaces after delimiters, words beginning with `I` (`Is`, `It`, `In`, `Ice`), lowercase `i`, `I` in the middle/end of sentences, and 25 seeded-random multi-sentence strings.
- **Avoided ambiguities**: Contractions/punctuation directly attached to `I` (e.g., `"I'm"`, `"I,"`, where word-split and regex `\bI\b` disagree), non-space whitespace (`\n`, `\t`), single-word degenerate fragments like `"I."`, and leading spaces before the very first sentence (where standard `re.split(r'[.?!]\s*', S)` + `s[:2] == 'I '` and `.strip().split()` implementations diverge).
- **Output comparison**: Exact integer (`numbers.Integral`, non-`bool`).
- **Timeout**: `6.0 s`.

### P097 — `multiply(a, b)`
- **Valid inputs**: Arbitrary integers `a, b` across all sign combinations (`+/+`, `+/-`, `-/+`, `-/-`), explicitly including negative integers whose unit digits are not `0` or `5` (e.g., `-13`, `-14`, `-19`) to catch Python's negative `% 10` pitfall, plus zeros, single digits, huge integers (`10**30`), and 30 seeded-random pairs.
- **Avoided ambiguities**: Non-integer inputs.
- **Output comparison**: Exact integer (`numbers.Integral`, non-`bool`).
- **Timeout**: `6.0 s`.

### P108 — `count_nums(arr)`
- **Valid inputs**: Lists of integers including `[]`, `0`, positive integers, 1-digit negative integers, multi-digit negative integers whose signed digit sum is `< 0`, `== 0` (must NOT count since strict `> 0`), and `> 0`, asymmetric pairs like `[-19, -91]` (catching negating the last digit instead of the first), large negative numbers, and 25 seeded-random lists.
- **Avoided ambiguities**: None; the signed-digit rule is completely specified.
- **Output comparison**: Exact integer (`numbers.Integral`, non-`bool`).
- **Timeout**: `6.0 s`.

### P117 — `select_words(s, n)`
- **Valid inputs**: Strings containing only ASCII letters (`A-Z`, `a-z`) and ASCII spaces `' '`, with non-negative integer `n >= 0` (`n = 0` tested on `""` and single-spaced strings so `split()` and `split(' ')` agree; multi-space strings tested only with `n >= 1`). Explicitly tests uppercase vowels/consonants, `y`/`Y` as consonants (consistent with `"Mary"` having 3 consonants in the docstring), duplicate words preserving order and original casing, and 25 seeded-random cases.
- **Avoided ambiguities**: Combining `n == 0` with leading/trailing/repeated spaces (where `s.split(' ')` creates empty tokens with 0 consonants), non-ASCII letters, digits, or punctuation (excluded by the docstring note), and negative `n`.
- **Output comparison**: Exact `list` of `str`.
- **Timeout**: `6.0 s`.

### P122 — `add_elements(arr, k)`
- **Valid inputs**: Non-empty integer lists obeying `1 <= len(arr) <= 100` and `1 <= k <= len(arr)`. Includes `k = 1`, `k = len(arr)`, `len = 100`, elements at exact boundaries (`-101, -100, -99, -15, -9, 0, 9, 99, 100, 101`), negative 2-digit integers (a minus sign is not a digit, so `-99 <= x <= 99` has at most two digits), and small elements after index `k - 1` (must be ignored), plus 25 seeded-random lists.
- **Avoided ambiguities**: Empty lists, `len(arr) > 100`, or `k` outside `[1, len(arr)]` (all violate explicit constraints).
- **Output comparison**: Exact integer (`numbers.Integral`, non-`bool`).
- **Timeout**: `6.0 s`.

### P129 — `minPath(grid, k)`
- **Valid inputs**: `N x N` grids (`N >= 2`) containing every integer in `1..N*N` exactly once, and positive integers `k >= 1`. Tests `k = 1`, even/odd `k`, `k > N*N`, diagonal traps (diagonal neighbor smaller than all edge neighbors), Python negative-index wraparound traps (`1` at `(0, 0)` with `2` at `(0, N-1)` and `3` at `(N-1, 0)`), `1` at every corner and interior with minimum neighbor in all 4 cardinal directions, `4x4`/`5x5` grids where all neighbors of `1` exceed `10`, and 11 seeded-random grids. Sizes are kept moderate (`N <= 5`, `k <= 10` for `N = 2`, `k <= 7` for `N <= 4`, `k <= 5` for `N = 5`) so both optimal `O(N^2 + k)` solutions and DP/BFS/pruned-DFS solutions pass easily.
- **Avoided ambiguities**: Non-square grids, `N < 2`, duplicate/missing values, or `k <= 0`.
- **Output comparison**: Exact `list` of integers (`numbers.Integral`, non-`bool`).
- **Timeout**: `10.0 s`.

### P140 — `fix_spaces(text)`
- **Valid inputs**: Strings with ASCII spaces `' '` in runs of length `1`, `2` (replaced by `"__"`), and `3, 4, 5, 6` (each entire run replaced by a single `"-"`), at leading, middle, and trailing positions (explicitly testing 2 trailing spaces `"a  " -> "a__"` and 4+ spaces `"a    b" -> "a-b"`), all-space strings, `""`, strings already containing `_` and `-` (e.g., `"a___b" -> "a___b"`, catching implementations that convert spaces to `_` first and then collapse `_{3,}`), and 25 seeded-random strings.
- **Avoided ambiguities**: Tabs `\t` or newlines `\n` (docstring refers specifically to spaces).
- **Output comparison**: Exact `str`.
- **Timeout**: `6.0 s`.

### P142 — `sum_squares(lst)`
- **Valid inputs**: Lists of integers including `[]`, single-element lists, negative values, values divisible by 3 or 4 at non-multiple indices, lists reaching indices `12` and `24` (multiples of both 3 and 4, which must be squared rather than cubed or transformed twice), length 200 list, and 25 seeded-random lists.
- **Avoided ambiguities**: Non-integer elements.
- **Output comparison**: Exact integer (`numbers.Integral`, non-`bool`).
- **Timeout**: `6.0 s`.

### P148 — `bf(planet1, planet2)`
- **Valid inputs**: All `8 x 8 = 64` ordered pairs of the eight official capitalized planet names (`Mercury`, `Venus`, `Earth`, `Mars`, `Jupiter`, `Saturn`, `Uranus`, `Neptune`), covering forward spans, reversed spans (must still be sorted by proximity to the Sun), single-planet results (must be a 1-tuple such as `("Venus",)`, never a bare `str`), adjacent planets, identical planets, plus invalid names (`"Pluto"`, `"Sun"`, `"Moon"`, `"Makemake"`, `""`, `"Earth "`, `" Mercury"`, `"Foo"`).
- **Avoided ambiguities**: Lowercase spellings of real planets (e.g., `"earth"`), since the docstring does not explicitly state whether capitalization normalization is forbidden; non-planet names like `"Pluto"`, `"Sun"`, and `""` test invalid-name handling unambiguously.
- **Output comparison**: Exact `tuple` of `str` (rejecting `list` and bare `str`).
- **Timeout**: `6.0 s`.

### P150 — `x_or_y(n, x, y)`
- **Valid inputs**: Integers `n` covering non-primes `< 2` (`1, 0, -1, -2, -7, -100`), small primes (`2, 3, 5, ...`), prime squares (`4, 9, 25, 49, 121, 169, 289, 841, 7921`), semiprimes (`91, 143`), base-2 Fermat pseudoprimes and Carmichael numbers (`341, 561, 1105, 1729, 2821, 6601`), larger primes up to `9973`, and 25 seeded-random integers in `[-50, 5000]`. `x` and `y` cover integers, floats, strings, lists, tuples, booleans, `None`, and falsy `x` values (`0, "", None, False`) to catch `is_prime(n) and x or y` bugs. `n` is kept `<= 10000` so simple `O(n)` trial division finishes in milliseconds.
- **Avoided ambiguities**: Non-integer `n`, `float('nan')` for `x`/`y`, or huge cryptographic primes requiring Miller-Rabin.
- **Output comparison**: Exact type and value equality (`type(actual) is type(expected) and actual == expected`), preserving `x`/`y` faithfully (e.g., distinguishing `False` from `0`).
- **Timeout**: `10.0 s`.
