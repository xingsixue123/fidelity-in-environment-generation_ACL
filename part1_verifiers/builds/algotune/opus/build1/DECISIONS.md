# Validator decisions

## General policy (all 25 files)

* `is_solution(problem, solution)` wraps the check in `try/except BaseException` (re-raising only
  `KeyboardInterrupt`), silences warnings and numpy floating-point errors, and returns a plain `bool`. Hostile
  objects (raising `__array__`/`__len__`/`__float__`, `SystemExit`, generators, rigged float subclasses, NaN/inf,
  bools, huge ints) are rejected. The problem is never mutated. No randomness without a fixed seed.
* Every submitted value is first copied into a plain float64/int64/complex128 numpy array: numbers only, no strings
  (except where the description allows them), no bools where a number is expected. Integral floats are
  accepted as indices/labels. Lists, tuples and numpy arrays are interchangeable unless noted.
* Unique-answer numeric tasks use ~1e-6 relative tolerances (Frobenius norm or a natural scale). Orthonormality is
  checked as max |Q^T Q - I| <= 1e-6. Every reference is measured at 1e-12 or better, noise of 1e-9 passes and
  errors of 1e-4 fail. float32-quality answers are borderline by design.
* Optimisation tasks are judged by the objective of the submitted answer, recomputed by the validator, against an
  optimum or bound the validator computes itself (never against the solver's own claimed value).
* Reference outputs are accepted except where the reference is wrong for the description (max_flow_min_cost
  always, kernel_density_estimation for cosine kernels where sklearn returns NaN/+inf). The validator costs at
  most about the time of the reference solve (measured 0.1–3x at moderate sizes).

## Per task

* **capacitated_facility_location**: dict with all 3 keys; y and x are 0/1 within 1e-6 (bools allowed). Every
  customer is assigned exactly once, only to open facilities, and capacities hold (1e-6 rel). `objective_value`
  equals the recomputed cost within 1e-4 rel. Optimality: the cost is ≤ a HiGHS incumbent·(1+1e-6), or within
  HiGHS' default MIP gap (1e-4) of the proven HiGHS lower bound (scipy `milp`). That gap is the reference's own
  notion of "optimal".
* **convex_hull**: distinct valid indices (≥3) and `hull_points` = points[indices] (1e-9 rel). Strictly convex and
  counter-clockwise, any start vertex. Exactly collinear (180°) vertices are rejected; rounding-level negative turns
  are tolerated. Total turning must be 2π (no double winding). All points must be inside or on the boundary (1e-9
  of the coordinate scale; O(n log h) fan test). The description's example is clockwise despite the text saying
  CCW 3 times; I follow the text (scipy/Qhull is CCW and never emits collinear vertices).
* **eigenvectors_real**: a (values, vectors) tuple/list. Values sorted descending and within 1e-6·‖A‖₂ of
  `eigvalsh`. Vectors orthonormal (1e-6) with residual ‖Av−λv‖ ≤ 1e-6·‖A‖₂. Accepted both as rows (reference
  layout) and as columns (the description's example uses columns). Any sign or basis of a repeated eigenspace is
  accepted.
* **gzip_compression**: bytes (also bytearray/memoryview). Length ≤ `gzip.compress(pt, 9, mtime=0)`. Must be a
  valid gzip stream: magic bytes, CRC32 and ISIZE checked by zlib, multi-member and zero padding allowed as in
  Python's gzip, no trailing garbage, not empty. The content must equal the plaintext exactly. Decompression is
  bounded to len(plaintext)+1 bytes, so bombs fail fast. Any header fields (e.g. mtime) are allowed.
* **kd_tree**: indices n_q×k (distinct, valid), sorted by true distance. The neighbour set must be the exact kNN:
  sorted returned squared distances ≤ true k smallest + tol, with tol = 5e-6·(max‖p‖²+max‖q‖²). The faiss
  reference is float32 with error ~3e-7 of that scale; ties may be broken either way. Reported distances may be
  Euclidean (as described) or squared (what the faiss reference actually returns), but consistently.
* **kernel_density_estimation**: one value per query (−inf allowed, NaN/+inf not). Each value must agree (same
  −inf pattern, |Δ| ≤ 1e-6+1e-7·|v|) with the exact log-density (brute-force log-sum-exp), with sklearn's
  reference, or for the cosine kernel with the exact sum using sklearn's cosine constant. Two findings motivate
  this:
  * sklearn's tree KDE is wrong far in the tails: −41 where the exact value is −2164, and finite values near −38
    where a compact kernel has no support.
  * sklearn's cosine normalisation is wrong for d≥2: NaN for d=4,8,12,…, +inf for d=45,47,55.

  The correct cosine constant S_{d−1}∫₀¹r^{d−1}cos(πr/2)dr is used for the exact value.
* **kmeans**: n ints in [0,k); cost = within-cluster SS with cluster means. Accepted if (a) the cost is ≤ 1.02 ×
  the best of sklearn KMeans runs (n_init 1 and 3, seed 0), or (b) the labelling is a converged Lloyd fixed point
  (exactly k clusters, reassignment gain ≤ 1e-6 rel) with cost ≤ 3 × a single-run anchor. (b) is needed because
  the reference (one k-means++ run, unseeded) itself returns local optima up to 2.2× the best. Random,
  unconverged and degenerate labellings fail.
* **lasso**: a vector of length d. Its objective must be ≤ f*·(1+1e-6), with f* from sklearn Lasso at tol=1e-12.
  The reference is ~1e-8 suboptimal; w·1.01 (≈5e-4) and 1e-6 noise (≈1e-5) fail.
* **lu_factorization**: P is a permutation (0/1 within 1e-6), L is unit lower-triangular and U upper-triangular
  (off-pattern ≤ 1e-6·max). ‖PLU−A‖_F ≤ 1e-6‖A‖_F with the description's convention A = P·L·U; the PA = LU
  convention fails unless P is symmetric. Any stable pivoting is accepted.
* **matrix_sqrt**: X as numbers or strings like "1+2j". ‖X²−A‖_F ≤ 1e-6·max(‖A‖_F, ‖X‖_F²), and every
  eigenvalue of X has Re ≥ −1e-8·max|eig|. Together these give the principal root; non-principal roots and −X fail.
* **max_flow_min_cost**: 0 ≤ F ≤ capacity and conservation (1e-6·max cap). The flow value equals the max flow and
  the cost is ≤ the min cost (1e-6 rel), computed with networkx using the `cost` attribute. **The reference ignores
  costs**: it calls `nx.max_flow_min_cost` with the default `weight="weight"`, but the edges store `cost`. Its
  flows are max flows but not min-cost (25/25 tested instances) and are rejected, because the description asks for
  a min-cost max flow and accepting any max flow would let solvers skip the costly part. Fractional optimal flows
  are accepted.
* **minimum_spanning_tree**: `[u,v,w]` edges of the graph, either orientation, with the true weight (1e-6). No
  duplicates, acyclic, num_nodes−c edges (a spanning forest if disconnected, as networkx does), and total weight =
  the Kruskal optimum (1e-9 rel). Any MST is accepted (3-decimal weights make ties common). Order is not checked:
  the text says sort by (u,v) but the example is sorted by weight.
* **minimum_volume_ellipsoid**: X symmetric (1e-6) and positive definite; coverage max‖Xa+Y‖ ≤ 1+1e-6;
  objective_value = −log det X (1e-6). Optimality: the objective of the rescaled feasible ellipsoid
  (−log det X + d·log r) must be ≤ the CVXPY/CLARABEL optimum + 1e-6·max(1,|f*|,d). The rescaling means the
  feasibility slack cannot be used to win.
* **ode_lotkavolterra**: 2 positive numbers within 1e-5·|ref|+1e-8 of a tight DOP853 solution (1e-12) or of the
  reference RK45 solution. The reference drifts ~1e-6 relative over long horizons, so both are accepted.
* **ode_stiff_robertson**: 3 numbers within 1e-5·|ref|+1e-11 of the reference Radau solution, which was measured
  within 1e-9 of a much tighter solve. The small atol keeps y2 (1e-5…1e-9) checked; y2=0 fails.
* **pca**: an r×n_features matrix with orthonormal rows (1e-6). Captured variance ‖(X−mean)Vᵀ‖² ≥ (1−1e-6) × the
  sum of the top-r eigenvalues. Any basis/rotation of the optimal subspace is accepted, since the description
  defines V only through this objective. Uncentred PCA passes here because the data mean lies in the signal
  subspace.
* **polynomial_mixed**: exactly deg finite complex/real numbers, sorted by non-increasing real part (1e-6
  tolerance; the imaginary tie-break is not checked because conjugate pairs tie only up to rounding). The roots
  must either match `np.roots` as a multiset within 1e-6 norm-relative (the description's rule), or be backward
  stable (re-expanded coefficients within 1e-9 of the absolute-value polynomial's coefficients). The second route
  is needed because from degree ~20 the roots are ill-conditioned and `np.roots` itself is off by >1e-6 (by 0.4 at
  degree 100).
* **procrustes**: G orthogonal (1e-6, det ±1 allowed) and ‖G−UVᵀ‖_F ≤ 1e-6√n; for a nearly singular BAᵀ, an
  objective deficit ≤ 1e-9·Σσ is accepted instead.
* **psd_cone_projection**: ‖X−X*‖_F ≤ 1e-6‖A‖_F with X* from `eigh`. Complex arrays are accepted only if
  numerically real (the reference uses `eig`).
* **qr_factorization**: Q m×k with orthonormal columns, R k×n upper-triangular (1e-6·max|R|), and
  ‖QR−A‖_F ≤ 1e-6‖A‖_F. Any diagonal signs are accepted.
* **randomized_svd**: U n×k and V m×k orthonormal (1e-6); S ≥ 0 in any order. Sorted S must be within 1e-6·σ₁ of
  the true top-k singular values, and the reconstruction error ≤ (1+1e-4) × the optimal rank-k error. Fallback: an
  answer as good as the reference's own (relevant only for spectra without a gap). The reference is essentially
  exact here, and one power iteration suffices; none (n_iter=0) fails.
* **shortest_path_dijkstra**: an n×n list/array; None or +inf marks unreachable pairs. The unreachable set must
  match scipy's and the distances match within 1e-6 rel. Strings, NaN and −inf fail. The explicit zeros in the CSR
  data are diagonal entries only and are irrelevant.
* **spectral_clustering**: a dict with "labels" (any int ids, between 2 and k distinct). An optional "n_clusters"
  must equal k or the number of distinct labels. Accepted if any of:
  * (a) ARI ≥ 0.95 with the reference (sklearn, seed 42);
  * (b) with an eigengap, k-means cost in the normalised-Laplacian embedding ≤ 1.3 × the reference's;
  * (c) without a gap (more components than k), normalised cut ≤ 1.3 × the reference's.

  Measured: legitimate seed/eigensolver variants are ≤ 1.07×, discretize/cluster_qr up to ~1.5×, random labels
  ≥ 2.4×. NCut alone is not accepted, because isolating low-degree nodes games it. Rare numerically unlucky
  sklearn runs that merge true graph components are rejected.
* **tsp**: a closed tour of n+1 cities (first = last, a permutation); any start city. Its length must equal the
  optimum, proven by CP-SAT warm-started with the tour; a tour already at the assignment lower bound is accepted
  without CP-SAT. The closing return city is required, per the description.
* **vertex_cover**: distinct valid indices (not a 0/1 indicator vector) covering every edge with i<j and
  A[i][j]==1. Minimality is proven by Minicard: no cover of size |S|−1 exists. Any minimum cover is accepted.
