# DECISIONS

Deliverable: `verifier.py` exposing `verify(task_id, code) -> "PASS" | "FAIL"`. Everything is generated inside
that single file (no data files). `selftest/` holds my own tests of the grader (not needed at grading time).

## How a verdict is produced

1. `task_id` is looked up (case/whitespace-insensitive); an unknown id, a non-`str` code, or empty code gives `FAIL`.
   If the *whole* submission is one markdown-fenced block it is unwrapped first; otherwise the code is used verbatim.
2. Test inputs are generated deterministically (fixed seed per task): the cases written in the statement, hand-picked
   edge cases, and random cases. That is about 60 to 260 cases per task. Expected outputs come from reference
   implementations that live only in the grader process.
3. The submission runs in a **separate subprocess** (`sys.executable`). It runs in an empty temp working directory,
   with stdin, stdout and stderr detached, and in its own process group, which is killed afterwards. Limits:
   - address space 4 GiB
   - CPU 40 s
   - file size 200 MB
   - stack 512 MB
   - recursion limit 20000
   - BLAS/OMP threads set to 1
   - hard wall-clock timeout of 12 s (16 s for P129), plus an 8 s limit per call inside the child
4. The child execs the source with `__name__ = "submission"`. `if __name__ == "__main__":` blocks therefore do not
   run, and a top-level crash, `sys.exit`, `os._exit` or hang means `FAIL`. It then calls the required function
   **positionally** on every case. It receives inputs only, never the expected outputs. The returned values are
   written to a JSON file with explicit type tags (bool/int/float/str/list/tuple/None; numpy scalars become Python
   scalars, anything else is "unsupported"). The parent compares them with the expected values.
5. `PASS` only if the function exists, loads, never raises or times out, and every result matches. Any internal
   error in the grader also yields `FAIL`; `verify` never raises.

Comparison is by default **type-strict**:
- `bool` must be `bool`
- `int` must be `int` (not `float`, not `bool`)
- `str` must be `str`
- `list` and `tuple` must match exactly (a tuple is not accepted where a list is required, and vice versa)

Float results (P021, P045) are compared with a tolerance instead.

Inputs are treated as valid only where the statement determines the answer. Where the statement is silent or
ambiguous about the domain I do **not** test (listed below). Where the statement's plain meaning is clear but a
common implementation or the original reference disagrees with it, I follow the plain meaning (the divergences are
marked **[plain meaning]**).

## Per task

| Task | Valid inputs tested | Output check / notes |
|---|---|---|
| **P001** `separate_paren_groups` | Strings made of `(`, `)` and spaces that are a concatenation of balanced top-level groups, with random spaces anywhere (including leading and trailing), `""` and `" "`, nesting up to 400 deep, ~900 chars | `list[str]` exactly; groups contain no spaces |
| **P003** `below_zero` | int lists (including `[]`, a balance of exactly 0, a dip that recovers, large values, 5000 elements) | must be a real `bool` (statement says "return True/False") |
| **P021** `rescale_to_unit` | float lists, length ≥ 2, **max > min**, negatives, duplicates, large offsets, length 2000 | `list` of numbers, same length, absolute tolerance 1e-6. All-equal lists are not tested (division by zero, undefined). Int lists are not tested (the type is `List[float]`) |
| **P044** `change_base` | `x` ≥ 0 (`x` up to 10^18), `base` 2..9 | exact `str`. `0` must give `"0"` **[plain meaning]**: the original reference returns `""`, which I treat as a bug. Negative `x` and bases outside 2..9 are not tested |
| **P045** `triangle_area` | positive ints and floats | number (int or float) within 1e-9 relative; `a*h//2` fails because (5,3) must give 7.5 |
| **P049** `modp` | `n` ≥ 0 up to 10^6, `p` ≥ 2 up to ~10^18 | exact `int`. A float implementation fails on large `n`. A naive `2**n % p` or an O(n) loop still passes (n ≤ 10^6). `p = 1` is not tested (degenerate) |
| **P051** `remove_vowels` | ASCII strings with upper/lower case, digits, punctuation, spaces, `\n`, `\r`, `\t` | exact `str`; only `aeiouAEIOU` are removed (`y` is not a vowel) and nothing is stripped |
| **P068** `pluck` | non-negative int lists, including `[]`, all-odd, duplicates of the minimum, zero, and two arrays of 10000 elements | exact `list`: `[value, index]` or `[]` (a tuple fails) |
| **P079** `decimal_to_binary` | ints ≥ 0 (including `0`, which gives `"db0db"`, and values up to 10^20) | exact `str`. Negative values are not tested |
| **P087** `get_row` | ragged int lists (empty rows, empty list, negative values), int `x`, up to 300 rows | exact `list` of **tuples** `(row, col)`; rows ascending, columns descending within a row |
| **P091** `is_bored` | text made only of letters and single spaces with delimiters `. ? !` (also `" !"`, no space after the delimiter, repeated delimiters, last sentence without a delimiter, `""`). The first word of a sentence is compared case-sensitively with `I` | exact `int`. Words such as `Is`, `It`, `Ice`, `bIt`, `IT`, `i` do not count and a mid-sentence `I` does not count. A sentence that is only `I` (`"Hello. I"`, `"I."`) counts **[plain meaning]**: it fails the common `re.split(...)` + `startswith('I ')` implementation. Commas, apostrophes (`I'm`), tabs/newlines and leading whitespace at the very start of the text are not tested |
| **P097** `multiply` | any ints, including negatives and 0, up to 10^18 | exact `int` = `(abs(a)%10)*(abs(b)%10)`. Negative numbers use the unit digit of the number as written, so `-12` has unit digit 2 **[plain meaning]**. `abs(a % 10)` is wrong for e.g. -12 and fails; it only works for the statement's example `-15` by coincidence |
| **P108** `count_nums` | int lists, positive, negative and zero, up to 10^18 (including `-10`, `-11`, `-100`, `-123`) | exact `int`. Signed-digit sum: `-123` is `-1+2+3`; strictly `> 0` counts; `0` does not |
| **P117** `select_words` | letters and spaces only, `n` ≥ 1, `s` may be `""`, `" "`, have leading, trailing or repeated spaces; mixed case | exact `list[str]` in order. Vowels are `aeiou` case-insensitively, so `y` is a consonant. `n = 0` is not tested ("natural number") |
| **P122** `add_elements` | `1 <= k <= len(arr) <= 100`; ints include 0, 1-digit and 2-digit negatives (`-10..-99`), `±100`, large values | exact `int`. "At most two digits" means `abs(x) < 100`, so `-10` and `-99` count **[plain meaning]**. `len(str(x)) <= 2` is wrong for them and fails. Only `arr[:k]` is summed |
| **P129** `minPath` | N×N grids that are permutations of 1..N² (N 2..10), k ≥ 1, mostly ≤ 12, but also 20..200 on small grids | exact `list[int]` of length `k`. The expected answer is `[1, m, 1, m, ...]` with `m` the smallest neighbour of the cell holding 1. I checked it offline against a DP and a full DFS. Larger `k` cases defeat brute-force enumeration (they time out, 16 s) but not DP or the closed form |
| **P140** `fix_spaces` | strings of letters, digits, `_ - .` and plain spaces (no tabs/newlines); runs of 0..10+ spaces at the start, middle and end | exact `str`. A run of 1 or 2 spaces becomes the same number of `_`; a run of ≥ 3 becomes one `-`. This includes **trailing** runs **[plain meaning]**: the original reference collapses a trailing `"  "` to one `_`, and I treat that as a bug |
| **P142** `sum_squares` | int lists (including `[]`, negatives, up to 1000 elements); index 0 counts as a multiple of 3 | exact `int`. Index % 3 == 0 gives the square; else index % 4 == 0 gives the cube; else unchanged |
| **P148** `bf` | all 64 pairs of valid planets (including same planet), plus invalid names (`Pluto`, `Sun`, `""`, `Neptunee`, ...) in either argument | exact **tuple** (empty `()` for invalid names or neighbours/equal planets), ordered by distance from the sun regardless of argument order. The example `("Venus")` in the docstring is read as a one-element tuple `("Venus",)` because the text says "return a tuple". A list or a bare string fails. Lower-case planet names are not tested (ambiguous) |
| **P150** `x_or_y` | n from -12 to 129 plus larger values up to ~10^6 (Carmichael numbers, squares of primes, large primes); `x`, `y` may be ints, strings, lists or floats | returns `x` if n is prime else `y` (type and value must match). `1`, `0` and negative numbers are not prime. O(n) trial division still passes in time |

## Other decisions

- **Time limits.** A correct solution takes tens of milliseconds. A hang, a stdout flood or an infinite
  loop is cut off after at most 8 s per call and 12 s per submission (16 s for P129), so one `verify` call
  stays well under 30 s.
- **Print/side effects.** Printing at import or call time, writing files, background threads or processes
  (killed afterwards) and monkey-patching are tolerated and have no influence on the verdict, because results travel
  via a file written by the runner and the submission never sees the expected values.
- **Statement examples.** All examples from the docstrings are included as test cases (the P087 example is a doctest-like `==`).
- **What I could not do.** The grader environment is Python 3.12 + numpy; I only had Python 3.10 without numpy
  here. The code uses nothing version specific. The numpy-scalar path in the runner (converted via `.item()`) is
  untested.

## Self-tests (`selftest/`)

- `selftest/run_tests.py`: ~125 hand-written correct variants and deliberately wrong variants over all 20 tasks
  (`subs.py`). All get the intended verdict.
- `selftest/hostile.py`: infinite loops, stdout floods, memory bombs, `sys.exit`/`os._exit`, syntax errors, missing
  function, stdin reads, background processes, odd arguments. All behave as intended.
- `selftest/check_refs.py`: cross-checks the reference implementations against independent re-implementations. The
  only differences are the five intentional **[plain meaning]** divergences above (P044 x=0, P091 bare `I`,
  P097 negatives, P122 -10..-99, P140 trailing double space).
