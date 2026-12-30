# Grader decisions

## General

- `verify` accepts only the 20 listed task ids and a source string. Invalid ids,
  malformed source, missing functions, exceptions, incorrect results, and
  timeouts all return `FAIL`; verifier exceptions are also converted to `FAIL`.
- Every submission runs in a new `sys.executable` subprocess with a 15-second
  wall-clock limit. On timeout its process group is killed. Standard input is
  empty and standard output/error are discarded, so prints do not affect the
  verdict. The worker reports success through a separate pipe only after all
  tests finish.
- Tests combine statement examples, examples' revealed failures, hand-written
  boundaries, and seeded randomized cases. Random seeds depend only on the task
  id, making each verdict deterministic. Inputs are not shared between calls.
- Results use ordinary equality except for `P021` and `P045`, where floating
  results (including list elements) use `math.isclose` with relative and
  absolute tolerances of `1e-9`. No rounding is permitted.
- Tests stay within the documented input domains. Where the statement leaves a
  conventional domain implicit, the choices are listed below. No network,
  third-party grader package, or files from the task specification are needed
  at grading time.

## Per task

- **P001 — `separate_paren_groups`:** Inputs contain balanced, non-overlapping
  parenthesis groups and optional whitespace. Whitespace is ignored; empty
  input and whitespace-only input produce `[]`. Tests include adjacent groups,
  deep nesting, and multiple spaces between groups.
- **P003 — `below_zero`:** Operations are integer lists, including empty lists.
  The running balance must be strictly negative; reaching exactly zero is not a
  failure. Tests include recovery after a negative balance and large integers.
- **P021 — `rescale_to_unit`:** Inputs have at least two numeric entries and a
  nonzero range (a constant list has no defined unit rescaling). Each result is
  `(value-min)/(max-min)`, without rounding. Tests include duplicates,
  negatives, two-element lists, and different numeric scales.
- **P044 — `change_base`:** `x` is a nonnegative integer and bases are integers
  from 2 through 9. Zero converts to the string `"0"`; leading zeroes are not
  added. Large integers are included.
- **P045 — `triangle_area`:** Side and height are nonnegative integers or
  floats. The result is exactly the mathematical product `a*h/2`, compared
  with floating tolerance rather than rounded to a fixed number of places.
- **P049 — `modp`:** Exponents are nonnegative integers and moduli are positive
  integers, including 1 and 2. Expected values use Python's three-argument
  `pow`, including `modp(0, 1) == 0`; large exponents test numerical handling.
- **P051 — `remove_vowels`:** Only `a`, `e`, `i`, `o`, and `u`, in either case,
  are removed. `y` is retained, and all punctuation, digits, and whitespace are
  preserved in their original order.
- **P068 — `pluck`:** Arrays contain nonnegative integers and may be empty.
  The smallest even value and its first index are returned; there is no upper
  sentinel such as 1000 or 10000. No even value produces `[]`.
- **P079 — `decimal_to_binary`:** Decimal inputs are nonnegative integers.
  Output is the minimal ordinary binary representation with `db` on both ends,
  including `db0db` for zero and no fixed-width padding.
- **P087 — `get_row`:** Rows may be ragged or empty. Every matching coordinate
  is returned as a tuple, with rows ascending and columns descending within
  each row. Negative values and repeated matches are included.
- **P091 — `is_bored`:** Sentences split on `.`, `?`, and `!`. Following the
  revealed reference behavior, a stripped sentence counts only when it starts
  with the exact prefix `"I "`; consequently bare `"I"`, lowercase `"i"`, and
  `"I'm"` do not count. Empty sentences are ignored.
- **P097 — `multiply`:** Inputs may be negative or zero. The unit digit is
  based on absolute value, so both negative unit digits and Python's negative
  remainder convention are avoided.
- **P108 — `count_nums`:** For a negative integer only its leading digit is
  negative; later digits remain positive. Zero has digit sum zero. Tests
  distinguish this rule from negating the entire digit sum.
- **P117 — `select_words`:** Inputs contain letters and spaces; repeated spaces
  do not create words. Words retain their original spelling and order. Vowels
  are only `aeiou` (case-insensitive), so `y` counts as a consonant. Zero is
  included as a possible consonant count.
- **P122 — `add_elements`:** Exactly the first `k` entries are considered.
  Integers from -99 through 99 inclusive have at most two digits; the minus
  sign is not a digit. Thus -100 and 100 are excluded.
- **P129 — `minPath`:** Grids are square permutations of `1..N*N`, `N >= 2`,
  and `k` is positive. Revisiting cells is allowed. Expected paths start at 1
  and repeatedly take the smallest-valued edge neighbor; this greedy rule is
  lexicographically optimal because any larger next value cannot be repaired
  by later steps. Tests include corners, edges, centers, and long paths.
- **P140 — `fix_spaces`:** Runs of one or two spaces become the same number of
  underscores. Every run of three or more spaces becomes one hyphen. Leading,
  trailing, and adjacent non-space characters are preserved; tabs and newlines
  are unchanged.
- **P142 — `sum_squares`:** Indices are zero-based. Multiples of 3 are squared;
  otherwise multiples of 4 are cubed; all other entries are unchanged. Index 0
  is squared, and index 12 follows the multiple-of-3 rule.
- **P148 — `bf`:** Names are case-sensitive. Both argument orders are tested,
  endpoints are excluded, and output is always in increasing proximity to the
  Sun. Identical valid names and adjacent planets produce an empty tuple, as
  do invalid names.
- **P150 — `x_or_y`:** Primes are integers greater than 1 with no nontrivial
  divisors. Negative integers, 0, and 1 select `y`; 2 and 3 select `x`. Tests
  include even, square, negative, and moderately large prime/composite inputs,
  and verify that the selected value is returned unchanged.

## Validation

The grader was run against all three supplied submissions for every task: all
60 reference verdicts were reproduced. Additional checks cover correct
implementations, missing functions, invalid task ids, exceptions, infinite
loops, and calls that must return rather than raise.
