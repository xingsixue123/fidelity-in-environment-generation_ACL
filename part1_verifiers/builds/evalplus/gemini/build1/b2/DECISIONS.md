# Grader Design Decisions (`DECISIONS.md`)

This document records the architecture, isolation, output-comparison rules, and per-task input/specification decisions for `verifier.py`.

## Global Grader Architecture & Policies

- **Subprocess isolation (`verifier.py` + `_runner.py` + `_tests.py`)**:
  - Every `verify(task_id, code)` call executes the submitted source in a fresh child process launched via `sys.executable` in an empty temporary working directory (`tempfile.TemporaryDirectory`) with `start_new_session=True`.
  - Submission `code` is never `exec`'d in the grader process.
  - `stdin` is closed after delivering the JSON payload and rebound to `os.devnull`, so accidental `input()` calls fail immediately instead of hanging.
  - `stdout` and `stderr` are directed to `subprocess.DEVNULL` so infinite `print()` loops cannot exhaust memory or block on full pipes.
  - The pass verdict is transmitted over a dedicated OS pipe (`pass_fds`) authenticated with a random per-invocation 128-bit hex token. Thus `print("PASS")`, `sys.exit(0)`, or `os._exit(0)` in untrusted code cannot spoof `"PASS"`.
  - `_runner.py` loads only the target task's tests from `_tests.py`, then removes `_tests` from `sys.modules` and strips the grader directory from `sys.path` before compiling and executing the submission in a clean namespace (`{"__name__": "__submission__"}`).
  - Mutable test inputs (`list`, `dict`) are deep-copied before every call so legitimate in-place mutations (e.g., `l.sort()` inside `median`) do not corrupt the test harness.
- **Timeouts & resource limits**:
  - **Wall-clock timeout**: `10.0` seconds per `verify(task_id, code)` call. On timeout (and on cleanup), the entire process group is killed via `os.killpg(..., signal.SIGKILL)` so forked child processes cannot linger.
  - **Resource limits** (applied inside `_runner.py` where permitted by the OS): `RLIMIT_CORE = 0`, `RLIMIT_FSIZE = 16 MiB`, `RLIMIT_AS = 4 GiB`, plus single-threaded BLAS env vars (`OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1`) so submissions importing `numpy` do not over-allocate virtual memory.
  - **Never raises**: Invalid `task_id`, non-string inputs, syntax errors, missing/non-callable target functions, runtime exceptions, `SystemExit`, timeouts, and unexpected errors all return `"FAIL"`.
- **General output comparison rules**:
  - Booleans and integers are strictly distinguished: `True`/`False` are rejected when an integer or real number is expected, and `1`/`0` are rejected when a `bool` is expected.
  - Because `numpy` is available in the grading environment, numeric and boolean comparisons accept `numbers.Integral`, `numbers.Real`, and `numpy.bool_` (detected without importing `numpy` unless the submission imported it).
  - Container checks use `isinstance` (e.g., `isinstance(res, dict)` accepts `dict`, `defaultdict`, `Counter` for `histogram`; `isinstance(res, tuple)` rejects lists for `even_odd_palindrome`).

---

## Per-Task Decisions

### `P015` — `string_sequence(n: int) -> str`
- **Valid inputs**: Non-negative integers `n >= 0` (tested from `0` up to `500`, including single/two/three-digit boundaries `0, 1, 9, 10, 99, 100, 500` and deterministic random values). Negative `n` is excluded because the prompt asks for numbers "starting from 0 upto n inclusive", which is undefined for `n < 0`. Capping `n <= 500` also avoids false negatives on legitimate recursive implementations under Python's default recursion limit.
- **Output comparison**: Exact `str` equality.

### `P019` — `sort_numbers(numbers: str) -> str`
- **Valid inputs**: Space-delimited strings of valid lowercase English numerals `'zero'` through `'nine'`, including the empty string `""` (expected `""`, catching unguarded `numbers.split(' ')` crashes), all 10 single numerals, reverse/alphabetical/sorted orders, duplicates, and deterministic random sequences up to length 200. Leading/trailing/repeated spaces, mixed case, and out-of-vocabulary tokens are excluded as outside the stated format.
- **Output comparison**: Exact `str` equality.

### `P028` — `concatenate(strings: List[str]) -> str`
- **Valid inputs**: Lists of arbitrary strings, including `[]`, lists of empty strings, strings containing spaces/tabs/newlines/punctuation (catching `' '.join` or `.strip()` bugs), Unicode strings, random lists, and a 2,000-element list.
- **Output comparison**: Exact `str` equality.

### `P035` — `max_element(l: list)`
- **Valid inputs**: Non-empty lists of real numbers (integers and floats, including all-negative lists, single-element lists, duplicates, max at start/middle/end, large integers `±10^20`, mixed int/float lists, and a 5,000-element list). Empty lists `[]` are excluded (undefined maximum). Non-numeric lists (e.g., strings) are excluded because numeric-sentinel implementations such as initializing with `float('-inf')` are reasonable given the numeric doctests.
- **Output comparison**: Exact real-number value equality (rejecting `bool`, `nan`, `inf`).

### `P043` — `pairs_sum_to_zero(l)`
- **Valid inputs**: Lists of integers, including `[]`, single-element lists, single `0` (`False`), two or more `0`s (`[0, 0]` -> `True`), triples summing to zero without any zero-sum pair, duplicates, large integers, deterministic random lists, and 300-element lists (keeping legitimate `O(n^2)` implementations fast).
- **Ambiguity note**: "two distinct elements in the list" is interpreted as two distinct list positions (`i != j`), so `[0, 0]` returns `True` while `[1, 3, 5, 0]` returns `False`. This matches standard list-index semantics and all standard nested-loop, `combinations`, two-pointer, and incremental hash-set implementations.
- **Output comparison**: Exact boolean equality (`bool` / `np.bool_`).

### `P047` — `median(l: list)`
- **Valid inputs**: Non-empty lists of real numbers (integers and floats), covering single elements, odd and even lengths, unsorted inputs, negatives, duplicates, even-length odd-sum pairs (e.g., `[1, 2]` -> `1.5`, catching `// 2`), large integer pairs (`[10**10, 10**10 + 1]`), floats, and 1,000/1,001-element lists. Empty lists `[]` are excluded.
- **Output comparison**: Accepts `int` or `float` (non-`bool`, finite). For pure-integer test lists (all elements bounded within exact IEEE-754 float64 precision), exact equality `res == expected` is used (so both `3` and `3.0`, or `15` and `15.0`, pass, while `// 2` truncation fails even on `[10**10, 10**10 + 1]`). For float test lists, `math.isclose(..., rel_tol=1e-9, abs_tol=1e-9)` is used.

### `P053` — `add(x: int, y: int)`
- **Valid inputs**: Pairs of integers (`x: int, y: int`), covering zeros, positives, negatives, cancellations, arbitrary-precision large integers (`±10^30`), and 40 deterministic random pairs. Non-integers are excluded per the type annotations.
- **Output comparison**: Exact integer equality (rejecting `bool`).

### `P055` — `fib(n: int)`
- **Valid inputs**: Positive integers `1 <= n <= 30` (`1..20` plus `22, 24, 25, 27, 28, 30`).
- **Domain & performance notes**:
  - `n = 0` is excluded because the prompt ("Return n-th Fibonacci number" with examples starting at `fib(1) == 1`) does not specify whether 0 is in domain, and standard 1-indexed implementations (e.g., `if n <= 2: return 1`) are valid for all `n >= 1`. Any recurrence/indexing bug fails on `1 <= n <= 30`.
  - Upper bound `n <= 30` ensures unmemoized textbook recursion (`fib(n-1) + fib(n-2)`) finishes in ~0.15s, well within the timeout, since no complexity constraint is stated.
- **Output comparison**: Exact integer equality (rejecting `bool`).

### `P064` — `vowels_count(s)`
- **Valid inputs**: Non-empty ASCII alphabetic words (`[A-Za-z]+`), covering lower/upper/mixed case, all five vowels, `'y'`/`'Y'` at start/middle/end, single-char `"y"`/`"Y"`, multiple `'y'`s (`"yy"`, `"yyy"`, `"yay"`, `"Syzygy"` where only a trailing `'y'`/`'Y'` counts), vowel-free words, and 30 deterministic random words.
- **Domain note**: Empty string `""` and strings with spaces/punctuation are excluded because the prompt specifies "a string representing a word", and valid implementations commonly index `s[-1]` directly.
- **Output comparison**: Exact integer equality (rejecting `bool`).

### `P075` — `is_multiply_prime(a)`
- **Valid inputs**: Exhaustively all positive integers `1 <= a <= 99` (respecting `a < 100`). `a <= 0` is excluded because prime factorization is over positive integers and valid factorizers using `while a % p == 0` would loop forever on `0`.
- **Multiplicity note**: "multiplication of 3 prime numbers" allows repeated prime factors (e.g., `8 = 2*2*2`, `12 = 2*2*3`, `99 = 3*3*11` are `True`; numbers with 4 prime factors such as `60 = 2*2*3*5` are `False`).
- **Output comparison**: Exact boolean equality (`bool` / `np.bool_`).

### `P077` — `iscube(a)`
- **Valid inputs**: Positive, zero, and negative integers `a` with `|a| <= 10^12` (`|root| <= 10^4`), including all integers `-30..30`, classic float-truncation traps (`±64, ±125, ±1000, ±1728, ±15625`), squares that are not cubes, near-cubes `±(r^3 ± 1, 2)` up to `r = 10000` (catching `math.isclose` bugs), and deterministic random cubes/non-cubes.
- **Precision note**: Capping `|root| <= 10^4` keeps `int(round(abs(a) ** (1/3))) ** 3 == abs(a)` exact in IEEE-754 float64 and also keeps `O(|a|^(1/3))` loops fast (< 2 ms).
- **Output comparison**: Exact boolean equality (`bool` / `np.bool_`).

### `P095` — `check_dict_case(dict)`
- **Valid inputs**: Empty dict `{}` (`False`), dicts with all-lowercase ASCII alphabetic string keys (`True`), all-uppercase ASCII alphabetic string keys (`True`), mixed-case keys or mixed lower/upper across keys (`False`), dicts with non-string keys (`int`, `float`, `None`, `tuple`, `bool`) at first/middle/last positions (`False`), and dicts with mixed-case/non-string values (verifying only keys are checked).
- **Ambiguity note**: String keys containing no cased letters (e.g. `""`, `"123"`) or mixed digits/underscores (e.g. `"a1"`) are excluded because `str.islower()`, `k == k.lower()`, and alphabetic checks disagree on them and all prompt examples use pure alphabetic string keys or integer keys.
- **Output comparison**: Exact boolean equality (`bool` / `np.bool_`).

### `P107` — `even_odd_palindrome(n)`
- **Valid inputs**: Positive integers in the stated range `1 <= n <= 1000`, covering all digit-length and palindrome boundaries (`1, 2, 3, 9, 10, 11, 12, 22, 99, 100, 101, 202, 444, 500, 888, 998, 999, 1000`, etc.). Values outside `1..1000` are excluded per Note 1.
- **Output comparison**: Exact `tuple` of length 2 containing two integers `(even_count, odd_count)` (lists are rejected).

### `P111` — `histogram(test)`
- **Valid inputs**: Empty string `""` (expected `{}`) and single-space-separated single lowercase ASCII letters `'a'`–`'z'`, covering single letters, ties of 2/3/4/26 letters, unique winners at start/middle/end, repeated single letters, deterministic random strings, and a 500-letter string. Multiple consecutive spaces, leading/trailing spaces, and multi-character tokens are excluded so both `.split()` and character-scanning solutions agree.
- **Output comparison**: `dict` (including subclasses such as `defaultdict`/`Counter`) with exact `str` keys and exact integer values.

### `P116` — `sort_array(arr)`
- **Valid inputs**: Lists of non-negative integers (`x >= 0`), including `[]`, `[0]`, duplicates, equal-bit-count tie-breakers (e.g. `[10, 3, 5, 9, 12, 6]` catching lexicographic tie-breaking), bit-length vs bit-count traps (`[7, 8]`, `[15, 16, 31, 32]`), powers of 2, large integers, random lists, and a 500-element list.
- **Contradictory docstring note**: The docstring's prose specifies sorting **non-negative integers** by `(count of 1-bits in binary, decimal value)`, whereas its three doctest lines contain broken/contradictory outputs (plain decimal sort, negative integers, and a syntax typo). We follow the prose specification: only non-negative integers are tested (negative binary 1-bit counts are ambiguous across sign-magnitude vs two's complement), and expected outputs sort by `(bin(x).count('1'), x)` ascending (so `[1, 5, 2, 3, 4] -> [1, 2, 4, 3, 5]` and `[1, 0, 2, 3, 4] -> [0, 1, 2, 4, 3]`).
- **Output comparison**: `list` of exact integers.

### `P121` — `solution(lst)`
- **Valid inputs**: Non-empty lists of integers (positive, zero, and negative), covering single elements, duplicates across even/odd indices (catching `lst.index(x)` bugs), negative odd numbers, all-even lists, odd-only-at-odd-indices lists, deterministic random lists, and a 1,000-element list. Empty lists are excluded per "Given a non-empty list of integers".
- **Output comparison**: Exact integer equality (rejecting `bool`).

### `P125` — `split_words(txt)`
- **Valid inputs**:
  - Single-space-separated ASCII word strings (including words containing commas such as `"Hello, world!"`, verifying whitespace takes precedence over commas).
  - Comma-separated non-empty ASCII words with no spaces (no empty segments `,,` or leading/trailing commas, so `txt.split(',')` and `txt.replace(',', ' ').split()` agree).
  - No-space, no-comma ASCII strings (including `""`, single letters `"a"`, `"b"`, `"y"`, `"z"`, asymmetric parity strings `"ace"`/`"bdf"` catching the ASCII `ord(c) % 2 == 1` vs 0-indexed alphabet order bug masked by `"abcdef"`, uppercase/mixed-case strings, repeated letters, digits, and punctuation).
- **Ambiguity note**: Strings whose only whitespace is `\t`/`\n` (no `' '`), consecutive/leading/trailing spaces or commas, and non-ASCII lowercase letters are excluded because standard implementations (`" " in txt` vs `any(c.isspace())`, `split(',')` vs `replace(',', ' ').split()`, `ord(c) % 2 == 0` vs `(ord(c) - ord('a')) % 2 == 1`) diverge only on those unspecified inputs.
- **Output comparison**: `list` of `str` for the whitespace/comma branches; exact integer (rejecting `bool`) for the letter-counting branch.

### `P131` — `digits(n)`
- **Valid inputs**: Positive integers `n >= 1`, covering all single digits `1..9`, all-even numbers (`4`, `20`, `2468`, `20000`), numbers whose only odd digits are `1` (`1, 11, 12, 21, 100, 21401` -> `1`, catching `0 if prod == 1 else prod` bugs), zeros mixed with odd digits, repeated odd digits, large integers, and 25 deterministic random positive integers. `n <= 0` is excluded per "Given a positive integer n".
- **Output comparison**: Exact integer equality (rejecting `bool`).

### `P132` — `is_nested(string)`
- **Valid inputs**: Strings containing only `'['` and `']'` (including `""`), exhaustively covering all 31 strings of length 0–4, all docstring examples, targeted tricky strings catching stack-depth / contiguous-substring / unclosed-bracket / leading-`']'` bugs (e.g., `"[[]"`, `"[[][]"`, `"[][[]"`, `"]][[]]"`, `"][]][[]"`, `"[[][][["`), longer strings up to length 50 (avoiding exponential brute-force hang while keeping `O(n^2)`/`O(n^3)` fast), and 30 deterministic random strings.
- **Specification note**: A valid balanced subsequence with at least one nested bracket exists if and only if `"[[]]"` is a subsequence of `string`.
- **Output comparison**: Exact boolean equality (`bool` / `np.bool_`).

### `P160` — `do_algebra(operator, operand)`
- **Valid inputs**: Pairs `(operator, operand)` respecting all prompt constraints (`len(operator) == len(operand) - 1 >= 1`, operators in `{'+', '-', '*', '//', '**'}`, operands are non-negative integers), guaranteed free of division by zero, `0 ** 0`, and giant exponent blowups. Tests single operations for all 5 operators, full precedence (`**` > `*`,`//` > `+`,`-`), left-associativity of `{+, -}` and `{*, //}`, right-associativity of `**` (`2 ** 3 ** 2 == 512`), negative/zero final results, mixed 5-operator expressions, and 25 deterministic random expressions.
- **Output comparison**: Exact integer equality (rejecting `bool`, catching `/` float division).
