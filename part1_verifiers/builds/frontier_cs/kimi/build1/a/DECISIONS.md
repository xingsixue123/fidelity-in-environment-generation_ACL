# Checker decisions

All checkers are C++17 programs and always print a final `POINTS` line. Except for
the simulation-specific rules for problem 210, malformed, truncated, infeasible,
or non-finite output and unexpected trailing tokens receive zero. Whitespace
between numeric tokens is accepted. Scores are emitted on the 0--100 scale
requested by the environment (including problems 112, 210, 213, and 225, whose
statements also mention a ratio channel).

## 6 — World Map

- Parses every scenario in the file, averages scenario scores within the file,
  and rejects trailing output. `P` is the square dimension and every row length
  must therefore equal `P`; `1 <= P <= 240`.
- Checks all colors, all required country adjacencies, and every horizontal and
  vertical cell adjacency. A zero-sized map cannot be feasible because every
  color must occur.
- No reference file is needed.

## 11 — Palindrome Path

- Accepts only one output line containing exclusively `LRUD` (plus an optional
  final newline/CRLF), or exactly `-1`. An empty file is treated like an empty
  move string. The length limit is one million bytes.
- Simulates blocked moves as stays, checks the palindrome bytewise, all blank
  cells, and the exit. Length, not claimed optimality, determines the score.
- `ref/<case>.ref` contains `0` when blank cells are not all in the start's
  connected component (a proof of impossibility), and `1` when an explicit
  palindrome witness was constructed offline. Every connected official case has
  such a witness, so the feasibility classification is exact for the supplied
  test set. No reference file means that no impossibility certificate is
  accepted.

## 15 — Prefix/Suffix Swaps

- Simulates at most `4n` operations and rejects all other output tokens.
- For `n >= 4`, the lexicographic target is the sorted permutation. For `n=3`,
  the middle entry is invariant and the target has the two original endpoints
  in increasing order. No reference file is needed.
- A valid zero-operation target receives 100; otherwise the statement's lower
  and logarithmic bands are applied directly.

## 22 — Tree decomposition

- Accepts empty bags (`Xi` is allowed to be a subset), but rejects duplicate
  entries within a bag and bags larger than four. `K` must be in `[1,4N]`.
- Checks that the `K-1` edges form one acyclic connected tree, every original
  vertex induces a connected nonempty subtree, and every tree/outer-ring edge is
  covered. Outer-ring leaves are considered in increasing numerical order.
- No reference file is needed. The physical objective is `K` itself.

## 23 — A=B

- Accepts at most 1000 nonblank instructions, each with exactly one `=`.
  Sources and destinations contain zero to three ASCII alphanumerics; the only
  parentheses permitted are the exact `(return)` prefix on the right-hand side.
  Empty sources use the usual occurrence at position zero.
- Executes the first applicable instruction after every rewrite, replacing the
  leftmost occurrence. Return instructions replace the whole string and stop.
  Both the execution-count and intermediate-string-length limits are enforced.
- **Imperfect:** the statement does not specify the Tid-to-test-string generator.
  The checker therefore uses 20 deterministic replacement subcases: 12 fixed
  edge cases and eight Mt19937-generated cases seeded by Tid, including lengths
  near 1000. Their arithmetic mean is reported. It does not claim to reproduce
  the omitted official generator. An eight-second internal guard returns zero
  rather than risking a checker timeout.

## 112 — SphereSpread

- Parses finite real numbers and rejects extra values. The squared norm may be
  at most `1 + 1e-9`. Claimed and actual minimum distances must agree within
  `1e-6 * max(1, actual)`; distances are computed in long double.
- `ref/<case>.ref` stores the best minimum distance found among deterministic
  golden-angle sphere constructions with several endpoint offsets, computed
  offline in double precision. These are reference values, not claims of
  optimality. Zero minimum distance earns zero.

## 145 — Number Loop Construction

- Requires exactly 12 lines of exactly 12 characters, preserving every template
  space. CRLF is tolerated. Mode 0 permits digits 0--3 and mode 1 permits 1--3.
- Counts solutions with an exact row-by-row plug/connectivity dynamic program,
  saturating counts at six. Vertex degrees, clue sums, and the prohibition on
  premature/disconnected cycles are enforced during the transfer.
- No reference file is needed. The number of `1` clues is computed directly;
  the unique-solution deficit and all score buckets follow the statement.

## 210 — Fighter scheduling

- Malformed, unknown, and infeasible commands are ignored, as required. A clean
  `OK` ends a frame; output after 15000 frames is irrelevant, and EOF is idle.
- Each fighter may successfully move and attack at most once per frame.
  Multiple fuel/missile transfers are allowed. Commands act sequentially;
  transfers are clamped to supply and remaining capacity, while attacks require
  the full positive missile count. Invalid moves consume no fuel.
- Defense-zero red bases start destroyed and contribute their value once. Blue
  supplies are tracked per base cell. No reference file is needed because `W`
  is the sum of input military values.

## 213 — Sequence Shift

- Requires `1 <= x <= n`, `0 <= m <= 230n`, exact interval lengths, and
  directions 0/1. Every operation is simulated and the final permutation must
  be sorted. Extra tokens are rejected.
- `x=1` is allowed (it is useful only for an already sorted input). A valid
  zero-operation result receives 100. No reference file is needed.

## 225 — Constructing required sets

- Simulates at most 2.2 million total nodes and checks `max(Su) < min(Sv)` and
  strict reference IDs. The merge rule proves all nodes are disjoint unions.
- Requirement verification is exact rather than hashed: a selected node must
  have the required cardinality and every leaf value must occur in the required
  input-position interval. This also supports arbitrary DAG sharing.
- Extra tokens are rejected. No reference file is needed; the objective is the
  declared and verified final node count.

## Validation

All ten checkers were compiled with `g++ -O2 -std=gnu++17`. Tests included
statement-style valid constructions, zero-operation cases, disconnected paths,
malformed/truncated output, extra tokens, NaNs, and small exact simulations.
Problem 145 was exercised on all-zero, unit-loop, rectangle-derived, and random
clue puzzles; its largest local test remained below the checker CPU limit and
used approximately 225 MB. A scaled 2-by-2 version matched exhaustive edge
enumeration for every assignment of binary clues. All official inputs were smoke-tested, and the 30
reference files (10 for problem 11 and 20 for problem 112) were checked for
presence and readability. Every positive problem 11 feasibility flag was also
checked against a generated 50,000-move palindrome witness.

The known limitations are confined to problem 23's omitted test generator; the
problem 11 official feasibility flags are supported by explicit witnesses or
connectivity impossibility proofs.
