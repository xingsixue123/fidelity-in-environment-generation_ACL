# Grader decisions (batch_0)

## Files

| file | purpose |
|---|---|
| `verifier.py` | `verify(task_id, code) -> "PASS"/"FAIL"` (also `verify_detailed(...) -> (verdict, reason)` for debugging; CLI: `python verifier.py P001 sub.py`) |
| `tests_data.json` | per task: function name, comparator, test inputs, expected outputs (type-tagged) — 4 902 tests in total |
| `gen_tests.py` | deterministic generator of `tests_data.json` (reference implementations, seeded random inputs, the statement's examples asserted against the references, every input checked against the domain below, P129 reference cross-checked by brute force) |
| `selftest/` | `run_selftest.py`: 147 hand-written correct / deliberately wrong / robustness cases (all behave as expected). `indep/` + `run_indep.py`: 80 solutions (4 per task) written independently from the statements alone by a separate agent that never saw these decisions; all 80 PASS, and on every contested point (P044 `x=0`, P097 negatives, P122 negatives, P140 trailing spaces, P150 `n<2`) it independently made the same choice as this grader |

## General rules (all tasks)

**Execution.** Every `verify` call starts one fresh subprocess (`sys.executable`, in a fresh temporary directory, own session/process group, stdin/stdout/stderr → `/dev/null`, `PYTHONHASHSEED=0`, BLAS thread variables = 1, address-space limit 4 GiB). The child compiles the submission and `exec`s it as a module called `solution` (**`__name__ != "__main__"`**, so `if __name__ == "__main__":` blocks don't run). Then it calls the function on every test input, passing a fresh deep copy each time, all in the same process. The child only serialises the return values into a type-tagged JSON file. All comparisons happen in the grader process, so a submission can't affect its own verdict by printing or patching modules.

**Time limit.** 20 s wall clock for the whole run of one task, enforced by killing the process group. Every correct solution I wrote finishes a task in 0.02–0.4 s. Even a naive O(n²) `pluck` on the 10 000-element inputs passes (about 2 s). So the limit only catches hangs and exponential blow-ups, and doesn't punish polynomial-but-slow code.

**FAIL** if any of these happen:
- syntax error (or a source that can't be compiled, e.g. a NUL byte or a lone surrogate);
- an exception at import time (including `NameError` from annotations such as `List[...]` without `from typing import List`, `SystemExit`, or `EOFError` from `input()` at module level);
- the function is missing or not callable;
- any call raises;
- the process crashes, exits early (e.g. `os._exit`) or times out;
- any output is wrong.

A program that does extra things (prints, starts threads or subprocesses, runs `doctest.testmod()`) is fine as long as it doesn't crash and the function is right. Leftover child processes are killed.

**Output comparison.** Unless a task says otherwise, the decoded return value must equal the expected value under Python `==` semantics, restricted to plain data:
- `list` and `tuple` are **different**, because Python's `[1, 2] != (1, 2)`;
- `str` must be `str`;
- numbers compare by value, so `3 == 3.0` and `True == 1`;
- numpy scalars are unwrapped to Python scalars;
- numpy arrays, generators, custom objects, `None` instead of a value, and outputs larger than 100 000 nodes or strings longer than 100 000 characters never match.

For the tasks that return floats there are tolerances (P021, P045, below).

**Domain policy.**
- I test only inputs the statement allows: its explicit constraints, its type hints, its examples, and what the wording clearly implies.
- Where the statement's meaning is clear, I follow the statement, even when the well-known reference solution for this problem disagrees. That covers P044 `x=0`, P097 negatives, P122 negative two-digit numbers, P140 trailing double space and P150 `n=0`.
- Where the statement is genuinely ambiguous, or an input is degenerate, I leave those inputs out of the tests, so every reasonable interpretation passes.

## Per-task decisions

### P001 `separate_paren_groups` — 177 tests, exact `list[str]`
- **Inputs:** strings over `(`, `)`, space, which after removing spaces are a concatenation of 1–8 balanced top-level groups (nesting depth up to about 25). Spaces can appear anywhere: inside groups, between groups, leading/trailing, several in a row. Some inputs have no spaces at all.
- **Edge cases:** also the statement example, the empty string → `[]`, and one long group (depth 40).
- **Expected output:** the top-level groups in order with all spaces removed.

### P003 `below_zero` — 178 tests, exact
- **Inputs:** lists of ints, including the empty list → `False`, walks that touch 0 exactly but never go below it (→ `False`), walks that dip below 0 and recover (→ `True`), and values up to ±10¹².
- **Expected output:** `True` as soon as the running balance is `< 0` (strictly). A returned `0`/`1` would be accepted as `False`/`True` under `==`.

### P021 `rescale_to_unit` — 131 tests, list of floats, abs/rel tolerance 1e-6 per element
- **Inputs:** lists of 2–30 floats in [-1000, 1000] (some integral, some with repeated min/max, some all negative). Lists where min == max are excluded: the transform is undefined there.
- **Comparison:** the result must be a `list` of the same length whose elements are real numbers within 1e-6 of `(x-min)/(max-min)`. A tuple or numpy array fails because the hint is `List[float]`; numpy float elements are fine.

### P044 `change_base` — 1365 tests, exact `str`
- **Inputs:** `x >= 0`, `2 <= base <= 9`. That covers all x in 0..69 for every base, `base**e - 1`, `base**e`, `base**e + 1` for e ≤ 30 (catches `math.log`-based digit counting), and random x up to 10²⁰.
- **x = 0 is included and must give `"0"`**, the string representation of zero. Returning `""` (what a bare `while x > 0` loop produces) is a FAIL.
- **Excluded:** negative x (the format of the sign isn't specified) and base 1 (degenerate; the statement says "less than 10", and base 0/1 make no sense).

### P045 `triangle_area` — 149 tests, single number, `math.isclose(rel_tol=1e-9, abs_tol=1e-9)`
- **Inputs:** positive int pairs, positive float pairs with 1–3 decimals, and mixed int/float pairs.
- **Expected output:** `a*h/2`. Any int/float (or Fraction/Decimal) value within tolerance is accepted; strings are not. Integer division (`a*h//2`) and rounding the result (e.g. to 2 decimals) fail.

### P049 `modp` — 172 tests, exact int
- **Inputs:** `n >= 0` and `p >= 2`, with p prime or composite (including even p, powers of two, and p up to about 2.3·10¹⁸).
- **Large n:** n goes up to 3000 in the random tests and up to 10⁶ in a few tests ("be aware of numerics").
  - A plain O(n) loop finishes in about 0.4 s, and `pow`, `2**n % p` and fast exponentiation are all fine.
  - `math.pow`/float approaches fail (overflow or precision loss), and so do Fermat shortcuts (`n % (p-1)`), which are wrong for p = 2 and composite p.
  - Naive linear recursion fails: it hits the recursion limit already on the statement's own example n = 1101.
- **Excluded:** p = 1 (degenerate modulus: `2**0 % 1` is 0, but "start at 1" implementations return 1), and negative n.

### P051 `remove_vowels` — 162 tests, exact `str`
- **Inputs:** random printable-ASCII strings including digits, punctuation, spaces, `\n` and `\t`, plus the examples.
- **Expected output:** vowels are `aeiouAEIOU` (the example `'aaBAA' -> 'B'` shows uppercase vowels are removed); `y` is **not** a vowel; every other character, including whitespace, is kept unchanged.
- **Excluded:** non-ASCII letters (whether `é` counts as a vowel is ambiguous).

### P068 `pluck` — 168 tests, exact `list`
- **Inputs:** lists of non-negative ints, length 0..50 plus two lists of length 10 000 (the stated maximum). The empty list is included (Example 3 explicitly gives `[]`, despite the stated constraint `1 <= length`). Also all-odd lists → `[]`, zeros (the smallest possible even value), and ties.
- **Expected output:** `[smallest even value, its first index]`. A tuple fails, since the statement says "returned in a list".

### P079 `decimal_to_binary` — 503 tests, exact `str`
- **Inputs:** 0..259, `2**e - 1`, `2**e`, `2**e + 1` for e in 8..69, and random values up to 10¹⁸.
- **Expected output:** `"db" + binary + "db"`. **0 → `"db0db"`**, because the binary representation of 0 is `"0"`; `"dbdb"` fails.
- **Excluded:** negative numbers (their format is unspecified).

### P087 `get_row` — 173 tests, exact `list` of `tuple`s
- **Inputs:** jagged lists (including empty rows and an empty outer list) of ints (some negative); x is sometimes absent.
- **Expected output:** coordinates ordered by row ascending, then by column descending within a row. They must be tuples (the statement says "list of tuples"), so `[[0, 0], ...]` fails.

### P091 `is_bored` — 186 tests, exact int
This statement is ambiguous at the edges, so the inputs come from a restricted grammar on which all reasonable readings agree:
- Words are purely alphabetic and separated by single spaces.
- Sentences end with `.`, `?` or `!`. A few use `...`, `?!`, `!!` or `??`, and a few have a space before the delimiter (`"I love It !"`). The last sentence may lack a delimiter.
- After a delimiter comes exactly one space and the next sentence. There's no leading or trailing whitespace, and `""` is included.
- A sentence that starts with the word `I` always has at least one more word after it.
- **Expected output:** the number of sentences whose first word is exactly `I`.
- **Tested traps:** `"Is …"`, `"It …"`, `"In …"`, `"Ice …"`, `"Iris …"`, `"bIt"`, and `I` in the middle of a sentence. None of these count.
- **Excluded as ambiguous:**
  - lowercase `i`;
  - a sentence consisting only of `I` (`"I."`);
  - `I` followed by punctuation or an apostrophe (`"I'm"`, `"I,"`);
  - no space or several spaces after a delimiter;
  - leading whitespace;
  - tabs and newlines.

### P097 `multiply` — 215 tests, exact int
- **Inputs:** arbitrary ints, many of them negative (the statement's example `multiply(14,-15)` shows negatives are valid).
- **Expected output:** the unit digit of a number is the last digit of its absolute value, so the answer is `(abs(a) % 10) * (abs(b) % 10)`. For example `multiply(-14, 3) == 12`.
  - Python-modulo solutions such as `abs(a % 10) * abs(b % 10)` (which gives 6 as the "unit digit" of -14) are a **FAIL**. They only agree with the statement when the negative number ends in 0 or 5.

### P108 `count_nums` — 180 tests, exact int
- **Inputs:** lists (including empty) of ints from small to ±10⁹, including 0, -10, -19, -91 and -100.
- **Expected output:** the count of numbers whose signed digit sum (first digit negative for negative numbers) is > 0.

### P117 `select_words` — 158 tests, exact `list[str]`
- **Inputs:** strings of letters and spaces only, as the statement promises. They include upper/lower case, `y`/`Y`, words made only of vowels, the empty string, and (in about 1/4 of the tests) multiple, leading or trailing spaces.
- **n is a natural number:** `n >= 1`. n = 0 is excluded, because "natural number" is ambiguous and n = 0 would make `split(' ')`'s empty strings count as words.
- **Definitions:** a word is a maximal run of letters. A consonant is any letter not in `aeiou`, case-insensitively, so `y` **is** a consonant: the example `"Mary"` has 3 consonants.
- **Expected output:** words in their original order.

### P122 `add_elements` — 181 tests, exact int
- **Inputs:** `1 <= len(arr) <= 100`, `1 <= k <= len(arr)`, and ints from the whole range, including negatives (the statement says "array of integers").
- **Expected output:** "At most two digits" counts digits, not the minus sign, so the condition is `abs(x) <= 99`. **-12 has two digits and is summed.**
  - `len(str(x)) <= 2` (which drops -10..-99) is a **FAIL**.
  - `x < 100` (which keeps -500) is a **FAIL**.

### P129 `minPath` — 127 tests, exact `list`
- **Inputs:** only valid inputs: N×N grids (N = 2..10, plus four 25×25 grids) holding a permutation of 1..N², with k from 1 to 60. The statement examples are included, and the HumanEval-style grids are kept only where they are valid permutations.
- **Expected output:** the unique lexicographically smallest walk, `[1, m, 1, m, …]` where m is the smallest neighbour of 1. The reference was cross-checked against brute force on all small cases.
- **Time limit:** DP, best-first search and greedy solutions run in ≤ 0.3 s. Enumerating all 4^(k-1) walks times out, and I treat that as a FAIL.

### P140 `fix_spaces` — 190 tests, exact `str`
- **Inputs:** strings of letters, digits, `.,!?-_'` and runs of 1–7 spaces anywhere, including leading and trailing runs and strings made only of spaces. Tabs and newlines are excluded (they're not "spaces").
- **Expected output:** each maximal run of more than 2 spaces becomes one `-`; runs of 1 or 2 spaces become the same number of `_`.
  - **This also applies at the end of the string:** `"a  "` → `"a__"` and `"  "` → `"__"`. HumanEval's reference emits a single `_` for a trailing run of two spaces, and that is a **FAIL** here.

### P142 `sum_squares` — 171 tests, exact int
- **Inputs:** lists of ints (empty, small, up to ±10⁶, length up to 40).
- **Expected output:** index % 3 == 0 → square; index % 4 == 0 and not % 3 → cube; otherwise unchanged; return the sum. Index 0 counts as a multiple of 3.

### P148 `bf` — 89 tests, exact `tuple`
- **Inputs:** all 64 ordered pairs of the eight exactly-capitalised names, plus invalid names: `Pluto`, `Sun`, `Moon`, `""`, `Earthh`, `Makemake`, `Ceres`, `Mercurius`, `Planet`, `Plutonium`.
- **Expected output:** a tuple of the planets strictly between the two, ordered by distance from the Sun, whatever the argument order. The same planet twice, or adjacent planets, give `()`. Any invalid name gives `()`.
- **Return type:** it must be a `tuple`; the example `("Venus")` is read as the 1-tuple `("Venus",)`. A list fails.
- **Excluded as ambiguous:** case variants (`"earth"`) and whitespace-padded names, since a solution may or may not normalise them.

### P150 `x_or_y` — 227 tests, exact
- **Inputs:** `n >= 0` (random up to 20 000, plus 104 729), x != y (ints).
- **Edge cases:** n = 0 and n = 1 are not prime, so they give y. HumanEval's reference returns x for n = 0, and that is a **FAIL**. Also squares of primes (9, 25, 49, 961, 9409), Carmichael numbers (561, 1105), products of two primes, and large primes.
- **Excluded:** negative n. Primality of negatives is convention-dependent, since in ring theory -7 is prime.
- **Time limit:** O(n) trial division is fast enough.
