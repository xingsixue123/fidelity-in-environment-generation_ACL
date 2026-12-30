# Validator decisions

Each `<task>.py` defines `is_solution(problem, solution) -> bool`. It never raises (everything runs inside
`try/except Exception -> False`) and never mutates `problem`. Owner answers are followed exactly; this file records how
they were implemented and every choice they leave open.

## Common rules (all tasks)

- **Accepted input types.** Containers must be builtin `list`/`tuple` (exact types) or a plain `numpy.ndarray`
  (exact type). Scalars must be builtin `int`/`float` (and `complex`/`str` where a task allows them) or numpy's own
  scalar types. `bool`/`numpy.bool_` never count as numbers, except CFLP's 0/1 fields. Generators, lazy or
  `__array__` wrappers, ndarray subclasses (`np.matrix`, masked arrays) and custom number classes are rejected, so a
  solver cannot defer work into the untimed validator (Q2). Object-dtype arrays are accepted only when they contain
  such scalars. Dicts, including subclasses, are read with `dict.get`, so overridden `__getitem__` never runs.
- **Shapes and values.** Shapes must match exactly. Values must be finite unless a task allows inf/None/NaN markers.
- **Isolation (Q3).** I assume the harness hands the validator a pristine (deep-copied) problem. Validators only read
  it and recompute every reference from it. There is no defence against an in-process solver that mutates the
  problem or monkeypatches numpy, beyond rejecting lazy objects.
- **Caching.** Expensive, deterministic reference results are cached in a small per-module LRU keyed by a SHA-256 of
  the problem data: CFLP, TSP and vertex-cover optima, MVEE, max-flow, kd-tree top-k and the spectral reference.
  Repeated checks of one instance are therefore cheap, and a changed problem simply gets a different key. kmeans is
  deliberately not cached (owner: fresh run on every call).
- **Time (Q18).** NP-hard checks use exact solvers sped up with the answer as a hint or by a single proof query. Each
  takes at most one reference-equivalent solve, usually much less. The internal limit is 1800 s for CP-SAT and
  HiGHS; hitting it means the reference failed, which rejects.
- **Sizes (Q16).** Tested up to: n=300 (matrix tasks), n=200 (rsvd, KDE, shortest paths, MST), n=150 (kd_tree),
  n=200000 (convex hull), n=100 (TSP, max flow), n=40 (MVEE), n=20 (CFLP), n=25 (vertex cover), n=100 (spectral).
- **Environment (Q24).** References are recomputed in the grading environment, so library or zlib differences shift
  the bar and the answer alike.

## Per task

- **capacitated_facility_location**
  - `objective_value` must be present but is ignored. `facility_status` (bool or finite number) is cast to bool, so
    any nonzero means open. `assignments` (numeric or bool) is rounded, and every rounded entry must be 0 or 1;
    values like 2 or -1 are rejected rather than clipped.
  - Feasibility is checked on the rounded values: each customer assigned exactly once, x ≤ y, and capacity within
    1e-6·(1+s_i).
  - Accept iff cost ≤ 1.01·OPT + 1e-6, where OPT is the HiGHS MIP optimum (`scipy.optimize.milp`). A 0.5%-gap solve
    decides when the answer is clearly inside (≤ 1.01·dual bound) or clearly outside (> 1.01·incumbent); otherwise a
    default-gap solve is used. No lower bound. A MIP failure rejects.
- **convex_hull**
  - `hull_vertices`: at least 3 distinct in-range indices; integral floats are cast to int.
  - `hull_points` must match `points[hull_vertices]` (allclose, rtol 1e-5, atol 1e-6); the geometry tests below run
    on `hull_points`.
  - Convexity has no tolerance: only a negative cross product between consecutive edges rejects; zero (a point on
    an edge) is fine.
  - Order: positive signed area (counter-clockwise), and polar angles around the vertex centroid must increase
    strictly, winding exactly once. This rejects clockwise order, pentagram-like double windings and back-tracking.
  - Containment: a point fails if (p2−p1)×(q−p1) < −1e-9. Each point is tested against the edge of its angular wedge
    and the two neighbouring edges, which is O(n log h) and exact for a convex polygon.
- **eigenvectors_real**
  - Answer is a tuple or list `(values, vectors)`; vectors are rows, vector i belonging to value i (Q9). A column
    layout fails the residual and orthonormality tests.
  - Values must be descending, with only rounding-level inversions (1e-12·scale) tolerated.
  - Row norms within 1e-6 of 1, max|VVᵀ−I| ≤ 1e-6, and per-pair residual ‖Av_i−λ_i v_i‖/‖A‖_F ≤ 1e-6.
- **gzip_compression**
  - Bytes subclasses are converted to plain bytes through the buffer protocol; bytearray, memoryview and str are
    rejected.
  - Accept iff `gzip.decompress` gives exactly the plaintext (multi-member streams and any header fields allowed)
    and length ≤ ceil(1.001·len(gzip level 9, mtime 0)). zlib-wrapped or raw deflate data fails as "not gzip".
  - Decompression first runs through a bounded re-implementation of `gzip.decompress`, so a decompression bomb
    cannot exhaust memory. An empty plaintext accepts `b""`, because `gzip.decompress(b"") == b""`.
- **kd_tree**
  - Indices: integers only (integral floats rejected), in range, no duplicates within a row.
  - Distances are squared Euclidean, non-negative, and ascending per query (a drop of more than 1e-5 rejects).
  - Each distance must equal ‖q−p_idx‖², and the exact float64 brute-force top-k (position by position), both within
    rtol = atol = 1e-4. So neighbours must be exact, with any index allowed among ties.
  - k is min(k, n_points). The brute force is chunked to bound memory.
- **kernel_density_estimation**
  - Reference is sklearn `KernelDensity(kernel, bandwidth).score_samples`; if it cannot be computed, reject.
  - The answer must be non-finite exactly where the reference is non-finite, and finite elsewhere. sklearn's cosine
    kernel returns NaN rather than −inf where the density is zero, so NaN reference entries count as non-finite, and
    any non-finite answer value is accepted there.
  - Finite entries need |a−r| ≤ 1e-6 + 1e-4|r|. `None` entries are rejected.
- **kmeans**
  - Labels: integers only (integral floats and bools rejected), length n, in [0, k); not all clusters need be used.
  - Accept iff 0.95·cost(labels) ≤ cost(ref) + 1e-5, where cost is the within-cluster sum of squares to cluster
    means (empty clusters skipped).
  - The reference is a fresh, unseeded `KMeans(n_clusters=k)` on every call, as the owner specified. This is the one
    intentionally non-deterministic validator: 323/324 checks of reference outputs passed. If the fit fails, the
    reference is all labels 0.
- **lasso**
  - w: length-d finite reals. Judged by objective only: (1/(2m))‖y−Xw‖² + 0.1‖w‖₁ ≤ that of a fresh sklearn
    `Lasso(alpha=0.1, fit_intercept=False)` + 1e-5. If the fit fails, the reference is w = 0.
- **lu_factorization**
  - P, L, U are n×n and finite. P entries within 1e-8 of 0 or 1, and the rounded P must be a permutation matrix (one
    1 per row and column; my addition, since the description requires a permutation).
  - Above-diagonal entries of L and below-diagonal entries of U within 1e-8 of 0. The diagonals are unconstrained,
    so L need not have a unit diagonal.
  - P@L@U ≈ A with allclose rtol = atol = 1e-6.
- **matrix_sqrt**
  - X must be a nested list (an ndarray X is rejected). Entries may be complex, real, or strings numpy parses
    (`'1+2j'`); unparsable strings reject.
  - The only test is X@X ≈ A (allclose, rtol 1e-5, atol 1e-8). The principal branch is not checked, per the owner
    ("X X ~ A is the whole test"), so a non-principal square root passes.
  - An empty X passes only if `scipy.linalg.sqrtm` fails or returns non-finite values.
- **max_flow_min_cost**
  - Real-valued flows are allowed. With tolerance 1e-5: flows ≥ 0, flow ≤ capacity on every ordered pair (so no flow
    on non-edges), no self-loop flow, no pair with flow in both directions, conservation at every node except s and
    t, out(s) = in(t), value ≥ reference max flow, and cost ≤ reference cost.
  - The module's reference calls `nx.max_flow_min_cost` with the default `weight='weight'`, but edges store
    `cost=`, so its flow is a maximum flow whose cost is **not** minimised (typically 20-50% above the true minimum).
    I mirror the reference exactly and use that flow's cost (from the cost matrix) as the bar. Otherwise the
    reference's own outputs would be rejected. Every true min-cost max flow passes.
- **minimum_spanning_tree**
  - Must equal the reference exactly: networkx Kruskal on the same graph, each edge (u<v), sorted by (u, v), same
    tie choices.
  - u and v are compared by value (integral floats OK, bools rejected); weights must be identical (==).
  - Edge containers may be lists, tuples or ndarray rows.
- **minimum_volume_ellipsoid**
  - X is d×d and symmetric (allclose, rtol 1e-5, atol 1e-8), with eigenvalues ≥ −1e-8 and a positive determinant;
    Y has shape (d,).
  - Every point satisfies ‖Xa_i+Y‖ ≤ 1+1e-8.
  - The reported objective equals −log det X within rtol 1e-5, atol 1e-8, and |obj−ref| ≤ 0.01|ref| + 1e-8.
  - ref: cvxpy/CLARABEL with the same model (SOC constraints vectorised). A failed reference rejects.
- **ode_lotkavolterra**
  - Answer has y0's shape, is finite and ≥ 0, and satisfies |y−ref| ≤ 1e-8 + 1e-5|ref|.
  - ref: `solve_ivp` RK45 with rtol = atol = 1e-10, exactly as the module. A failed reference rejects.
- **ode_stiff_robertson**
  - References: Radau (rtol 1e-11, atol 1e-9) and BDF (rtol 5e-10, atol 1e-9). They "agree" if
    |bdf−radau| ≤ 5e-9 + 5e-6|radau|; then rtol 3e-6, atol 3e-9, else rtol 1e-5, atol 1e-8. The answer must satisfy
    the bound against both references, for every component including y2.
  - Also every component ≥ −1e-10 and |Σy − Σy0| ≤ 5e-6. A failed reference rejects.
- **pca**
  - V is r×n_features and finite, with allclose(VVᵀ, I, rtol 1e-4, atol 1e-5).
  - Objective ‖X_c Vᵀ‖² ≥ (1−1e-4)·optimum − 1e-5, with the optimum from an exact SVD.
  - "Component alignment": every principal angle between span(V) and the exact top-r subspace has
    cos² ≥ 1 − 1e-4 − 1e-5. Any sign, order or rotation of a basis is accepted, since the objective is invariant to
    it. The alignment test is skipped if λ_r ≈ λ_{r+1} (gap ≤ 1e-6·λ_1, so the subspace is not unique).
- **polynomial_mixed**
  - Reference: `np.roots` under single-threaded BLAS, sorted descending by (real, imag), graded literally (Q7).
    Single-threading uses the task module's optional `threadpoolctl` import, copied verbatim with its fallback.
  - The answer must have the same length, finite entries (complex, real, or parsable strings) compared position by
    position: ‖a−r‖₂/(‖r‖₂+1e-12) ≤ 1e-6.
- **procrustes**
  - G must equal the reference polar factor UVᵀ of BAᵀ within allclose(rtol 1e-5, atol 1e-5).
  - My addition: only when BAᵀ is numerically rank-deficient (non-unique optimum), any orthogonal G (1e-5) whose
    objective is within rtol 1e-5 of the reference's also passes.
- **psd_cone_projection**
  - X must be finite and symmetric up to rounding: max|X−Xᵀ| ≤ 1e-6·max(1, max|X|). This is my addition; it is
    scale-aware so float32-level asymmetry is fine.
  - Eigenvalues of the symmetric part ≥ −1e-5, and ‖A−X‖_F ≤ (1+1e-5)·‖min(eig A, 0)‖₂ (the exact optimum) plus
    a 1e-10·max(1, ‖A‖) rounding slack.
- **qr_factorization**
  - Q is m×p and R is p×c, with p = min(m, c) (reduced) or m (complete). Finite entries.
  - allclose(QᵀQ, I, atol 1e-6) and allclose(QR, A, atol 1e-6), both with numpy's default rtol of 1e-5, since the
    owner specified only atol.
  - Entries below R's diagonal within 1e-6 of zero.
- **randomized_svd**
  - U is n×k, S has length k, V is m×k, all finite. Orthonormal columns: allclose(UᵀU, I, atol 1e-5), same for V.
  - S ≥ 0 and non-increasing; any increase rejects, ties are fine.
  - ‖A−U diag(S) Vᵀ‖_F / max(1, ‖A‖_F) ≤ min(0.9, 0.5·f·(1+max(n,m)/2000)·(1+2(1−k/min(n,m)))), with f = 2
    (ill-conditioned), 1.5 (sparse), 0.8 (low-rank), 1 otherwise. No reference singular values are compared.
- **shortest_path_dijkstra**
  - Reference: `scipy shortest_path(method='D', directed=False)`. Unreachable pairs may be `None` or +inf; NaN
    (other than a `None` converted by numpy) and −inf reject.
  - The unreachable pattern must equal the reference's; finite entries use allclose(rtol 1e-5, atol 1e-8).
  - An empty matrix passes only if the reference fails.
- **spectral_clustering**
  - Only `labels` is read. Labels must be non-negative integers; integral floats are cast to int. Distinct values:
    exactly k when n > k, one when k = 1, n when n ≤ k (the last two cases are then accepted outright).
  - Own deterministic reference: W = clip(S, 0, 1), symmetrised, zero diagonal; top-k eigenvectors of D^-½WD^-½;
    rows normalised; k-means with farthest-first initialisation (first centre farthest from the mean, ties to the
    lowest index) and 15 Lloyd iterations.
  - Weak graph if off-diagonal std < 1e-3, Laplacian gap λ_{k+1}−λ_k < 0.01, or W disconnected. The owner's
    thresholds, relaxations and floors are applied exactly. "Top 10% pairs" are the int(0.1·#pairs) largest
    similarities (stable sort); Ncut terms with zero volume count as 0.
  - **Shortcut deviation.** The literal rule (reject any labels matching an argmax over the first k columns or any
    k-column window) rejected the sklearn reference's own labels on 25% of small instances, because on clean data
    a window holding one point per cluster reproduces the true partition. Even raw-value equality rejected 13%. So:
    - labels identical to `argmax(S[:, :k])` are rejected outright;
    - labels inducing the same partition as the first-k or any window argmax, or with ARI ≥ 0.90 to another cheap
      pattern (equal contiguous blocks, round-robin, degree-rank blocks, argmax over k evenly spaced columns,
      first/last-k argmax), are "suspicious". They pass only with ≥ 2 structural signals, the floors, and full
      agreement: max(ARI, NMI) ≥ 0.95, or max(ARI, NMI) ≥ 0.5 with Ncut ≤ ref+0.02 and silhouette ≥ ref−0.02.
  - Without a reference: accept only on a non-weak graph with ≥ 3 structural signals.
  - Known consequences of the owner's thresholds: on weak, nearly structureless graphs near-random partitions can
    pass. sklearn outputs that merge clusters (silhouette > 0.2 below the reference) or collapse into singletons on
    disconnected graphs fail the floors (about 1/180 instances at n ≤ 12, 7/72 at n = 13-30).
- **tsp**
  - Integer tour entries only (integral floats rejected), exactly n+1 entries, starting and ending at 0, each other
    city exactly once. Every traversed distance must be > 0; n = 1 accepts `[0, 0]`.
  - Cost ≤ optimum: CP-SAT on the reference AddCircuit model, with the tour as a hint; the optimum is cached. No
    proof within 1800 s, or non-integer distances (no CP-SAT reference possible), rejects.
- **vertex_cover**
  - Vertices are ints or integral floats compared by value (bools rejected), in range. Coverage is checked by
    membership over edges i<j with A[i][j] == 1, as in the reference.
  - Length counting repeats must equal the minimum. One Minicard SAT call proves it ("cover of size ≤ len−1?"
    UNSAT → accept). If the SAT solver errors, the trivial reference (all n vertices) is used: valid cover with
    len ≤ n.
