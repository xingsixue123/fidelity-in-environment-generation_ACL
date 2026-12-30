# Grading decisions

Every call runs the submitted source in a fresh `sys.executable -I` subprocess. The
grader sends a fixed set of boundary cases and additional freshly generated cases,
then compares results in the parent process. Import-time errors, missing functions,
exceptions, unsupported outputs, and nonzero exits fail. The wall-clock limit is
6 seconds for the whole submission, including import and all calls; this keeps a
normal `verify` call well below 30 seconds. Standard output and standard error from
the submission are discarded. A result must have the specified shape: booleans are
booleans, strings are strings, lists are lists, and tuples are tuples. Integer and
float results with equal numeric values are accepted interchangeably, excluding
booleans. Other real-valued results use absolute or relative tolerance of `1e-9`.
The verifier uses no inputs outside the domains below.
The child also has a 1 GiB address-space limit and a 2 MB file-size limit;
subprocess groups are killed on timeout and cleaned up afterward.

| Task | Valid tested inputs and interpretation | Required result |
| --- | --- | --- |
| P000 `has_close_elements` | Finite float lists, including empty/singleton, and nonnegative thresholds. “Closer” means strictly less than the threshold. | Boolean for whether any distinct pair qualifies. Equal distance fails the strict comparison. |
| P002 `truncate_number` | Positive finite floats, including whole numbers. The integer part is `floor(number)` despite the informal “smaller” wording. | `number - floor(number)`, compared with `1e-9` tolerance. |
| P006 `parse_nested_parens` | Balanced parenthesis groups separated by spaces; empty input represents zero groups. | List of maximum nesting depths in group order. |
| P009 `rolling_max` | Lists of integers, including empty lists and negative values. | List of maximum values through each position. |
| P022 `filter_integers` | Lists containing ordinary JSON-like Python values: integers, booleans, floats, strings, lists, dicts, and `None`. | List retaining values whose exact type is `int`; booleans are excluded. |
| P023 `strlen` | Python strings, including Unicode, newlines and embedded NUL. | Python `len` in Unicode code points. |
| P032 `find_zero` | Coefficient lists with an even number of entries and a nonzero highest coefficient; tested degrees 1, 3 and 5. The supplied `poly` function defines coefficients by index; the repeated `xs[1]` in the prose is a typo. | Any finite real number whose polynomial residual is at most `1e-5 * max(1, sum(abs(c_i)*abs(x)**i))`. No particular root is required. |
| P039 `prime_fib` | Positive integer positions 1 through 8. Fibonacci starts `0, 1`; `2` is the first prime Fibonacci value. | The requested prime Fibonacci number. |
| P052 `below_threshold` | Integer lists, including empty, and integer thresholds. | Boolean `all(v < t for v in l)`; equality is not below. |
| P063 `fibfib` | Nonnegative integer positions through 50. | Exact recurrence value from seeds `0, 0, 1`. The larger positions check the requested efficiency. |
| P076 `is_simple_power` | Positive integer `x` and `n`. Exponent means a nonnegative integer. | Boolean for `x == n**k` for some `k >= 0`; thus `1` always qualifies and, for base `1`, no other value does. |
| P099 `closest_integer` | Ordinary signed decimal or integer strings with modest magnitudes. | Nearest integer, with exact half cases rounded away from zero. Decimal arithmetic defines the expected value. |
| P102 `choose_num` | Positive finite integer or fractional endpoints, including reversed ranges. | Largest even integer within the inclusive range, else `-1`. |
| P112 `reverse_delete` | Strings `s` and `c`, including empty strings and Unicode. Characters are matched exactly and case sensitively. | Tuple `(remaining_string, remaining_string == its_reverse)`; the empty string is a palindrome. |
| P123 `get_odd_collatz` | Positive integers through 1000. The sequence includes the starting value and terminal 1. | Increasing list of odd terms in the trajectory. |
| P124 `valid_date` | Arbitrary date strings. The only recognized format is exactly two ASCII month digits, `-`, two ASCII day digits, `-`, four ASCII year digits. | Boolean using the stated month limits. February always allows day 29; no leap-year or year-range rule is added, so `0000` is permitted. |
| P126 `is_sorted` | Lists of nonnegative integers, including empty. | Boolean: nondecreasing order, with no value appearing more than twice. |
| P127 `intersection` | Two closed integer intervals, each with start at most end, including negative endpoints and singletons. | `"YES"` iff `min(ends) - max(starts)` is prime, else `"NO"`. This is geometric length, not count of included integers. |
| P128 `prod_signs` | Lists of integers, including empty and zero. | `None` for empty; otherwise sum of absolute values times the product of signs (`-1`, `0`, `1`). |
| P135 `can_arrange` | Lists of distinct integers, including empty. | Largest zero-based index `i >= 1` with `arr[i] < arr[i-1]`, or `-1`. |
