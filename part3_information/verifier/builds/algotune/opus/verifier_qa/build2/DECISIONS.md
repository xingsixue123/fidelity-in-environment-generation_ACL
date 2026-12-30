# Validator decisions

Each `<task>.py` is self-contained (numpy / scipy / scikit-learn / cvxpy / networkx / ortools / python-sat / highspy;
`threadpoolctl`, a scikit-learn dependency, is used optionally for polynomial_mixed exactly as the task module does).
`is_solution` wraps everything in `try/except Exception` and returns a plain `bool`.

## Cross-cutting choices (questions the owner left open)

* **Input types (Q2).** Every file starts with the same sanitiser. Solutions are read only through C-level
  base-class methods (`list.__iter__`, `tuple.__iter__`, `dict.items`, `np.ndarray.view`) and copied into plain
  lists, str-keyed dicts, numeric numpy arrays and Python scalars. Accepted: list/tuple/dict and their subclasses
  (read as the base type), `np.ndarray` and subclasses (viewed as a plain array), numpy scalars, and object arrays
  whose elements are themselves acceptable. Rejected: generators, iterators, custom classes, objects with `__array__`
  or `__float__`, ragged arrays, and any other lazy wrapper. As a result no solver-defined code runs inside the
  validator, so a solver cannot push work into the untimed check. Strings are accepted only where the owner allowed
  them (complex entries in matrix_sqrt and polynomial_mixed). Bools are rejected wherever an integer index or label is
  expected. Every comparison is written so that NaN fails, and finiteness is checked explicitly.
* **Isolation / mutation (Q3).** Validators never mutate `problem`: arrays are copied before use, and the test suite
  checks this after every call. Library entry points are bound at import time (`from x import y as _y`), so
  monkeypatching a module attribute after import has no effect. Process isolation and deep-copying the problem
  before it reaches the solver are left to the harness; a validator cannot detect a problem that was altered
  before it was called.
* **Sizes tested (Q16).** I generated instances from tiny n (1–5) up to sizes where the reference takes roughly
  0.5–60 s. Examples: convex_hull 10^6 points; eigenvectors_real 1500; kd_tree 300; lu/qr 2000; MVEE 80; PCA 100;
  spectral_clustering 60–100; TSP 120; vertex_cover N=200; CFLP 25–30. At those sizes every validator ran in roughly
  0.1–5x the reference solve time; the NP-hard ones were usually faster than the reference.
* **NP-hard re-solves (Q18).** These do not repeat the reference's full search; they only prove what the test needs.
  TSP: the assignment-problem lower bound first, then one CP-SAT run that must prove "no tour of cost <= C-1" (600 s
  safety limit). Vertex cover: one Minicard call with a native at-most-(s-1) constraint, about 10x faster than the
  reference's binary search. CFLP: HiGHS on the same MIP with the answer as a warm start, an `objective_target` that
  stops as soon as a solution cheaper than cost/1.01 is found, and termination at a 0.9% gap; only undecided cases
  continue to the default 1e-4 gap (900 s safety limit). If a limit is reached before the test is decided, the
  answer is rejected.
* **Environment (Q24).** Nothing depends on thread count except polynomial_mixed, which runs `np.roots` under
  single-threaded BLAS as the owner specified. CFLP calls highspy directly rather than through cvxpy. Max-flow uses
  OR-Tools and falls back to networkx. MVEE uses a vectorised CLARABEL model and falls back to the task's loop model.
* **Reference failure (Q21).** I followed the owner's per-task rules; see the individual tasks below.

## Per task

* **capacitated_facility_location**: `objective_value` must be present, but it is never read. `facility_status`
  has n entries cast to bool (bools or numbers, any nonzero means open; NaN/inf rejected). `assignments` is n x m,
  rounded with `clip(round(x), 0, 1)`. Each customer must be served exactly once and only by an open facility; a
  facility's load may exceed its capacity by at most 1e-6·max(1, s_i). The cost is recomputed and must be
  <= 1.01·OPT + 1e-6, where OPT comes from HiGHS on the task's MIP. Accept when 1.01·dual bound already covers the
  cost; reject when a primal solution below (cost-1e-6)/1.01 is found. If neither can be decided, reject.
* **convex_hull**: `hull_vertices` must have >= 3 distinct, in-range indices; ints or integral floats are cast,
  while bools and fractional values are rejected. `hull_points` must equal `points[hull_vertices]` (rtol 1e-5,
  atol 1e-6). On `hull_points`: no strictly negative cross product between consecutive edges (zero is allowed, so
  collinear vertices pass), signed area > 0 (counter-clockwise), and no point with (p2-p1)×(q-p1) < -1e-9 for any
  edge. Containment is checked against the qhull extreme points, which is exact because the cross product is affine
  in q; this keeps it fast at 10^6 points.
* **eigenvectors_real**: Accepts a 2-element tuple or list (eigenvalues, eigenvectors). Eigenvectors are **rows**
  (lists or an n x n array), so a column layout fails. Checks: ||A Vᵀ − Vᵀ diag(λ)||_F/||A||_F <= 1e-6,
  |‖v_i‖−1| <= 1e-6, max|V Vᵀ − I| <= 1e-6. "Descending" allows λ_{i+1} − λ_i <= 1e-6·||A||_F, the same scale as
  the residual test, for near-degenerate pairs.
* **gzip_compression**: The value must be `bytes`; subclasses are copied to plain bytes, while bytearray,
  memoryview and str are rejected. Length must be <= ceil(1.001 × len(gzip level 9, mtime 0)), computed in exact
  integer arithmetic. `gzip.decompress` must return exactly the plaintext, so multi-member streams, any header
  fields and trailing NUL padding are fine, and zlib/raw deflate streams fail. First a bounded mirror of
  `gzip.decompress` limits output to len(plaintext)+1 bytes, so a decompression bomb is rejected cheaply.
* **kd_tree**: Indices must be true integers (floats and bools rejected), in range, with no duplicates in a row,
  shape (n_queries, min(k, n_points)). Distances are **squared** Euclidean: finite, >= 0, ascending per row (a
  decrease > 1e-5 rejects). Each must match the squared distance to its returned point and the exact top-k squared
  distances, both within rtol = atol = 1e-4. The exact top-k comes from a chunked float64 brute force. Ties may be
  broken either way. Boundary queries of the never-generated `hypercube_shell` distribution are not checked; the
  description does not ask for them.
* **kernel_density_estimation**: The reference is the task's own sklearn `KernelDensity` call; if it fails or the
  problem is invalid, every answer is rejected. The answer must be non-finite at exactly the reference's non-finite
  positions; None counts as non-finite, and -inf, NaN and +inf are all treated alike there, as the owner's rule says.
  Elsewhere it must be finite with |a−r| <= 1e-6 + 1e-4|r|. Note: sklearn's cosine kernel returns NaN for every
  query in some higher-dimensional instances, even where the true density is positive. Grading is literal against
  sklearn, so only non-finite answers pass there.
* **kmeans**: Labels must be a length-n sequence of true integers in [0, k); integral floats and bools are rejected,
  and unused clusters are allowed. cost = within-cluster SSE to each non-empty cluster's mean. Accept iff
  0.95·cost <= cost(reference) + 1e-5, where the reference is a fresh **unseeded** `KMeans(n_clusters=k)` run on
  every call. This is the owner's rule, so this validator is intentionally not deterministic. If KMeans fails, the
  reference is all labels 0.
* **lasso**: w must have shape (d,) and be finite. Judged by objective only: (1/2m)||y−Xw||² + 0.1||w||₁ must be
  <= the same objective of a fresh sklearn `Lasso(alpha=0.1, fit_intercept=False)` fit + 1e-5. If the fit fails,
  the reference is the zero vector.
* **lu_factorization**: P, L, U are finite n x n matrices. P's entries must be within 1e-8 of 0/1, and its rounded
  form must be a permutation matrix (bool P is accepted). Entries above L's diagonal and below U's diagonal must be
  within 1e-8 of 0; diagonals are free, and a unit diagonal is not required. `allclose(P L U, A, rtol=1e-6,
  atol=1e-6)`.
* **matrix_sqrt**: `X` must be a list (a list or tuple of rows); an ndarray as X is rejected, per the owner. Entries
  go through numpy's complex conversion, so parseable strings like '1+2j' are accepted. X must be finite n x n with
  `allclose(X@X, A, rtol=1e-5, atol=1e-8)`. That is the whole test, per the owner, so a non-principal root also
  passes. An empty X passes only if `scipy.linalg.sqrtm` raises or returns non-finite values.
* **max_flow_min_cost**: The answer is an n x n matrix of finite real flows. With absolute tolerance 1e-5: f >= 0;
  f <= capacity, which covers non-edges, self-loops and reverse edges (capacity is checked even though the owner's
  list omits it); no flow in both directions; conservation off s and t; out(s) − in(s) = in(t) − out(t). The flow
  value must be >= the max flow − 1e-5, and the cost <= the min cost + 1e-5. Value, conservation and cost are
  evaluated on the flow clipped to [0, cap] on real edges, so many tiny tolerated violations cannot add up into a
  fake saving. The reference is OR-Tools max-flow followed by min-cost flow for integer data, with networkx
  `max_flow_min_cost` (cost as `weight`) as fallback. **Drift found:** the task module stores costs under the edge
  attribute `cost`, which networkx ignores, so the module's `solve()` returns an arbitrary max flow. On generated
  instances it is min-cost in only about 20% of cases, and the rest are rejected because the description demands
  minimum cost.
* **minimum_spanning_tree**: The reference is recomputed exactly as in the task module (networkx Kruskal, u<v,
  sorted by (u,v)). The answer must match it entry by entry: same length; each edge a length-3 list, tuple or array
  row; u and v equal by value (ints or integral floats; bools rejected); weight identical (`==`). Orientation, order
  and tie choices must therefore match.
* **minimum_volume_ellipsoid**: X (d x d) and Y (d) must be finite. X must be symmetric
  (`allclose(X, Xᵀ, 1e-5, 1e-8)`), have eigenvalues >= −1e-8 and det X > 0. Every point must satisfy
  ||X a_i + Y|| <= 1 + 1e-8. `objective_value` must equal −log det X within 1e-8 + 1e-5|·|, and must be within
  1% (+1e-8) of the CLARABEL reference optimum in either direction. If the reference fails, reject.
* **ode_lotkavolterra**: The final state must have y0's shape and be finite and >= 0. Compared with solve_ivp RK45
  (rtol = atol = 1e-10), recomputed at validation time: |y − ref| <= 1e-8 + 1e-5|ref|. If integration fails,
  reject.
* **ode_stiff_robertson**: Shape (3,), finite, every component >= −1e-10, and |Σy − Σy0| <= 5e-6. There are two
  references, Radau (1e-11/1e-9) and BDF (5e-10/1e-9). If |radau − bdf| <= 5e-9 + 5e-6|radau|, tolerances are
  rtol 3e-6, atol 3e-9; otherwise rtol 1e-5, atol 1e-8. The answer must pass against both references. If either
  reference fails, reject.
* **pca**: V must be (n_components, n_features) and finite, with `allclose(V Vᵀ, I, rtol=1e-4, atol=1e-5)`. The
  captured variance ||(X − mean)Vᵀ||²_F must be >= OPT − (1e-5 + 1e-4·OPT), where OPT is the sum of the top
  n_components eigenvalues of the centred scatter matrix. Any orthonormal basis of the optimal subspace passes
  (signs, rotations). I compare against the exact optimum rather than sklearn's PCA, because sklearn's randomized
  solver is unseeded; sklearn's output passes in all tests.
* **polynomial_mixed**: The reference is `np.roots` under single-threaded BLAS, sorted descending by (real, imag),
  graded literally. The answer must be a 1-D sequence of the same length; numbers or parseable strings go through
  numpy complex conversion and must be finite. Comparison is position by position with
  ||a − ref||₂/(||ref||₂ + 1e-12) <= 1e-6, so the order is enforced.
* **procrustes**: `solution` must be n x n, finite, and satisfy `allclose(G, U Vᵀ, rtol=1e-5, atol=1e-5)`, where
  U Vᵀ comes from the SVD of B Aᵀ (the reference).
* **psd_cone_projection**: X must be n x n, finite and symmetric (`allclose(X, Xᵀ)`, default tolerances), with
  eigenvalues of the symmetrised X >= −1e-5. ||A − X||²_F must be <= OPT·(1 + 1e-5) + 1e-8, where
  OPT = Σ min(λ_i(A), 0)² is the exact projection's value.
* **qr_factorization**: Reduced form, Q (m x min(m,n)) and R (min(m,n) x n), both finite.
  `allclose(QᵀQ, I, atol=1e-6)`, `allclose(QR, A, atol=1e-6)` (numpy's default rtol 1e-5), and entries below R's
  diagonal within 1e-6 of 0. Sign conventions are free.
* **randomized_svd**: U (n x k), S (k) and V (m x k) must be finite. `allclose(UᵀU, I, atol=1e-5)` and likewise for
  V. S must be >= 0 and non-increasing (any increase rejects; ties are fine). Then
  ||A − U diag(S) Vᵀ||_F/max(1,||A||_F) <= min(0.9, 0.5·f·(1+max(n,m)/2000)·(1+2(1−k/min(n,m)))), with f = 2
  (ill_conditioned), 1.5 (sparse), 0.8 (low_rank) or 1. Singular values are not compared to a reference.
* **shortest_path_dijkstra**: The reference is `scipy.sparse.csgraph.shortest_path(method='D', directed=False)`.
  The answer must be n x n. Unreachable pairs may be None or +inf, exactly where the reference is inf. Other entries
  must be finite with |d − r| <= 1e-8 + 1e-5|r|. NaN, −inf and strings are rejected. An empty answer is accepted only
  if the reference fails.
* **spectral_clustering**: Only `labels` is read: n non-negative integer labels (integral floats cast; bools
  rejected) with exactly k distinct values, any values allowed (n <= k: n distinct values; k = 1: one value).
  Quality is judged against the owner's deterministic reference: W = clip(S, 0, 1) with zero diagonal; the k leading
  eigenvectors of D^-1/2 W D^-1/2, rows normalised; farthest-first initialisation starting from the row farthest
  from the mean embedding (ties go to the lowest index); then 15 Lloyd iterations. All owner thresholds are used as
  given (normal and weak-graph sets).
  My interpretations:
  * Ncut is the standard k-way **sum** over clusters of cut(C, V\C)/vol(C) (Shi–Malik). A mean-over-clusters
    variant accepted essentially the same sklearn answers (232 vs 231 of 240) but let random labels through
    4x as often (12 vs 3 of 240) and shortcut labels about 1.5x as often.
  * Silhouette uses sqrt(1 − S) as a precomputed distance.
  * Eigengap is λ_{k+1} − λ_k of the normalised Laplacian.
  * "Disconnected" means more than one connected component of W > 0.
  * "Full reference agreement" means ARI **and** NMI both reach the agreement threshold.
  * "Close" means ARI >= 0.90 with the pattern.
  Shortcuts: labels array-equal to argmax over the **first k columns** are rejected outright. The strict path
  (full agreement, floors and two signals) applies to: exact matches with any **other** contiguous k-column window;
  partitions close to the first-k argmax up to relabeling; and partitions close to contiguous index blocks, i mod k,
  argmax over evenly spaced anchor columns, or degree-quantile blocks. I softened outright rejection for non-first
  windows because, on well-separated instances, correct clusterings coincide exactly with some window's argmax in
  about 16% of cases. Rejecting those outright would reject correct answers.
  Known limits, measured on 480 generated instances (n = 1–30, seeds 0–39):
  * sklearn's own `solve()` output is accepted on 455 (≈95%). Of the 14 rejections I inspected, 11 are cases where
    its k-means is far worse than the reference (ground-truth ARI 0.09–0.75 vs 0.89–1.0), 2 are small k=2 cases
    where its labels equal argmax over the first 2 columns (the owner's outright rule), and 1 is a structureless
    k=2 graph.
  * On eigengap-weak graphs, the owner's relaxed thresholds (signals silhouette/modularity >= −0.02, Ncut slack
    0.20) are met by random labels, which therefore pass on ≈6% of instances. These are mostly k=2 graphs whose
    best cut (Ncut 0.82–0.95) is barely better than random (≈1.0). I kept the owner's thresholds: exploiting this
    requires computing the eigengap, i.e. the eigendecomposition, so it gives no speed advantage.
  If the reference cannot be computed: at least three structural signals on a non-weak graph.
* **tsp**: The tour must be exactly n+1 true integers (floats and bools rejected), start and end at 0, and visit
  every other city exactly once. Every traversed distance must be > 0, and the cost must equal the optimum. That is
  proved by the assignment-problem bound or by CP-SAT showing that no circuit costs <= cost − 1 (integer
  distances); any cheaper tour found, or an undecided run, means rejection. Non-integer matrices (never generated):
  CP-SAT optimum, compared with relative 1e-9. For n <= 1, only [0, 0] passes.
* **vertex_cover**: Entries are ints or integral floats compared by value (bools rejected), in range. Every edge
  (A[i][j] == 1, i < j) must be covered by membership. The length, counting repeats, must equal the minimum cover
  size, so a duplicate means rejection. One Minicard call proves that no cover of size len − 1 exists. If the SAT
  solver errors, the trivial reference (all vertices) applies, i.e. any valid cover of length <= N passes.
