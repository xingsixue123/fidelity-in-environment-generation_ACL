# Grader decisions

## Execution model

`verifier.py` exposes `verify(task_id, code)`. Each call compiles and executes the submitted source in a fresh child process started with `sys.executable` and a temporary working directory. The child receives the test inputs as JSON and reports results in a small typed JSON encoding. The parent process computes all expected values and performs all comparisons; it never executes submitted code.

- Overall wall-clock limit: 8 seconds per `verify` call.
- Child CPU soft/hard limit: 10/11 seconds.
- Timeouts, non-zero exits, malformed child output, missing functions, syntax/load errors, exceptions, unsupported result objects, and oversized outputs are all `FAIL`.
- Standard output/error from the submission is discarded.
- A result must have the required container shape: expected lists require a `list`, expected tuples require a `tuple`, and expected strings require a `str`.
- Integers are compared numerically; a numerically equal `float` is accepted. Floats use `math.isclose(..., rel_tol=1e-9, abs_tol=1e-12)`. Booleans and strings require exact values.
- Unknown task ids and non-string `code` return `FAIL`. The function catches all exceptions internally and never raises.

All test inputs are deterministic and curated from the statement, its examples, and nearby boundary cases. Unless a task says otherwise below, inputs are taken from its documented domain and expected outputs are computed directly from the specification.

## Per-task inputs and comparisons

### P001 `separate_paren_groups`
Inputs are strings of balanced, non-nested parenthesis groups, optionally containing spaces. Empty/space-only strings are valid and expect `[]`. Spaces are ignored, and grouping is tracked by parenthesis depth. Output must be a list of strings.

### P003 `below_zero`
Inputs are lists of integers, including empty lists and mixed positive/negative values. The running balance starts at zero. Output must be a boolean.

### P021 `rescale_to_unit`
Inputs are lists of at least two numbers with distinct minimum and maximum values. Lists whose maximum equals their minimum are excluded because the requested transform is undefined (division by zero). Expected values are `(x - min) / (max - min)`, compared with floating tolerance.

### P044 `change_base`
Inputs are non-negative integer `x` and integer bases from 2 through 9. Zero maps to `"0"`, one maps to `"1"`, and all outputs must be strings.

### P045 `triangle_area`
Inputs are non-negative numeric side lengths and heights, including integers, non-integer floats, and zero. Expected area is `0.5 * a * h`, compared with floating tolerance.

### P049 `modp`
Inputs are non-negative integers `n` and positive integers `p`, including `p = 1` and `p = 2`. Expected result is `pow(2, n, p)`.

### P051 `remove_vowels`
Inputs are arbitrary strings, including empty strings, uppercase letters, punctuation, whitespace, and newlines. Only `a`, `e`, `i`, `o`, `u` in either case are removed; `y` is retained.

### P068 `pluck`
Inputs are empty lists and lists of non-negative integers up to length 10000. The expected result is `[smallest_even_value, first_index_of_that_value]`, or `[]` if there is no even value. Output must be a list, not a tuple.

### P079 `decimal_to_binary`
Inputs are non-negative integers. The expected string is `"db" + binary_without_prefix + "db"`; zero is specifically `"db0db"` with no zero-padding.

### P087 `get_row`
Inputs are lists of lists (including empty and uneven rows) and an integer target. Coordinates are `(row, column)`. Results are ordered by row ascending and then by column descending, as a list of tuples.

### P091 `is_bored`
The input is a string. Sentences are split on any of `.`, `?`, or `!`. Following the observed reference behavior, a sentence counts only when its stripped text starts with the two-character prefix `"I "`; a standalone `"I"` does not count. Output is an integer count.

### P097 `multiply`
Inputs are arbitrary integers, including negatives and values ending in zero. The result is the product of the absolute values' final decimal digits.

### P108 `count_nums`
Inputs are lists of integers. The signed digit sum treats only the leading digit of a negative number as negative, e.g. `-123` gives `-1 + 2 + 3 = 4`. Count elements whose signed digit sum is strictly greater than zero.

### P117 `select_words`
Inputs contain only letters and spaces. The second argument is a non-negative integer consonant count. Words are separated on whitespace, empty words are ignored, and consonants are all letters other than `a`, `e`, `i`, `o`, `u` in either case; `y` is a consonant. Return matching words in their original order.

### P122 `add_elements`
Inputs satisfy the stated constraints: non-empty integer lists and `1 <= k <= len(arr)`. An element qualifies when the absolute value has at most two decimal digits, i.e. `abs(value) < 100`. Sum qualifying elements among the first `k`.

### P129 `minPath`
Inputs are square grids of size at least 2 containing each integer from 1 through `N*N` exactly once, plus a positive path length `k`. Revisiting cells is allowed, including when `k` exceeds the number of cells. The expected lexicographically minimum value sequence is computed by starting at value 1 and repeatedly choosing the smallest-valued adjacent cell; because all cell values are unique, this greedy choice gives the unique lexicographic minimum. Output must be a list of integers.

### P140 `fix_spaces`
Only literal space characters are transformed. Runs of one or two spaces become one underscore per space. Runs of three or more spaces become a single hyphen. Other characters are unchanged.

### P142 `sum_squares`
Inputs are lists of integers. Indexing is zero-based. An element at an index divisible by 3 is squared; otherwise an element at an index divisible by 4 is cubed; all other elements are unchanged. Return the sum.

### P148 `bf`
Inputs are two strings. The only valid planet names are `Mercury`, `Venus`, `Earth`, `Mars`, `Jupiter`, `Saturn`, `Uranus`, and `Neptune`, matched case-sensitively. Invalid names return `()`. Otherwise return a tuple of planets strictly between the two supplied orbits, in solar-system order, including `()` when the planets are the same.

### P150 `x_or_y`
Inputs are integers `n`, `x`, and `y`, where `n` may be negative, zero, or one. Return `x` exactly when `n` is prime (greater than 1 and having no positive divisor other than 1 and itself); otherwise return `y`. Outputs are compared numerically.
