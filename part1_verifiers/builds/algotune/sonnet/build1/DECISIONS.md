# Validator decisions (25 tasks)

One file `<task>.py` per task with `is_solution(problem, solution) -> bool`. Every validator is wrapped in
`try/except` (malformed input -> `False`), returns a plain `bool`, uses only numpy / scipy / scikit-learn / networkx /
ortools / cvxpy, no task-module imports, and is deterministic (fixed seeds; CP-SAT/MIP only used for exact optima).
`dev/` holds the scripts I used to test them (reference acceptance sweeps, perturbed/malformed outputs, fuzzing);
it is not needed by the validators.

General conventions: numeric outputs may be lists or numpy arrays of int/float dtype (strings, `None`, ragged
data, NaN/inf, wrong shapes are rejected); tolerances are "float64 round-off" level (1e-8..1e-9 relative) for
direct linear-algebra tasks, which also rejects float32-quality answers; optimisation tasks compare the objective
with a (recomputed) optimum; where an answer is only defined up to symmetry (signs, rotation inside a subspace,
cluster names, tie breaking) any representative is accepted.

## Defects found in the supplied references / descriptions (and how they are handled)

* **max_flow_min_cost: the reference ignores the costs.** It stores the cost as edge attribute `cost` but
  `nx.max_flow_min_cost` minimises the attribute `weight`, so it returns an arbitrary maximum flow (not min cost on
  14 of 18 instances I tried; OR-tools' min-cost-flow confirms the true optimum). The validator follows the task
  description (max flow value, then minimum cost, optimum computed with `weight=cost`), so the reference output is
  usually *rejected* by it.
* **kernel_density_estimation: sklearn (reference) is wrong in two situations.** (1) The cosine kernel normalisation
  in sklearn 1.6 is wrong for even dimension d (constant offset for d=2,6,10,..; NaN output for d=4,8,12,..).
  I accept the mathematically correct normalised density and, for even d where sklearn gives finite numbers, also
  the sklearn convention; for the NaN cases only the correct values can be accepted. (2) For compact kernels the
  kd-tree evaluation sometimes returns a spurious finite floor value (about -36 + log-normalisation) where the true
  density is exactly 0; at such points -inf or any value <= log(1e-12 * normalisation) is accepted.
* **kd_tree: the reference returns squared distances** (faiss `IndexFlatL2`) although the description says Euclidean.
  Both conventions are accepted (one convention for the whole output).
* **eigenvectors_real: description example vs reference disagree on the layout** (example: eigenvectors as columns;
  reference and text: one vector per list entry = rows). Both layouts are accepted.
* **spectral_clustering:** the description mentions `true_labels` and an `n_clusters` output key; the generated
  problem has no `true_labels` and the reference returns only `labels`. Correctness is judged without ground truth
  (see below); `n_clusters` in the output is optional but must be right if present.
* **polynomial_mixed:** `np.roots` (reference) is only accurate for low degree; for degree >= ~30-40 it differs from
  the true roots by 1e-6..1e-1 and for degree >~ 70 it does not even give roots (|p(z)| large). See below.
* **convex_hull:** the generated problem has no `"n"` key (only `points`); I use `points` only.

## Per task

* **capacitated_facility_location** - `facility_status` n bools (or 0/1), `assignments` n x m with entries in {0,1}
  (1e-6), each customer served by exactly one *open* facility, capacities respected (1e-9), `objective_value` equals
  the recomputed cost (1e-6 rel), cost <= optimum * (1 + 1e-4). Optimum from a HiGHS MIP (`scipy.optimize.milp`,
  same model as the reference, gap 1e-6); 1e-4 is HiGHS' default gap used by the reference, so a solution that is
  optimal within the solver's own tolerance is accepted.
* **convex_hull** - `hull_vertices` (distinct valid indices, no repeated first point) and `hull_points` (= points of
  those indices, 1e-9) in counter-clockwise order, any starting vertex. The polygon must be strictly convex (every
  vertex sticks out of the chord of its neighbours by > 1e-12*extent, so collinear boundary points are rejected, as the
  description demands interior angles < 180 degrees), turn exactly once (no star polygons) and contain all points
  (distance outside <= 1e-10*extent). Containment is checked in O((N+H) log H) via angular sectors (large circles OK).
* **eigenvectors_real** - `(eigenvalues, eigenvectors)` pair; n real eigenvalues in descending order (1e-9*scale tie
  tolerance), match `eigvalsh` (1e-8*scale), vectors orthonormal (1e-8) and `A v = lambda v` (residual 1e-8*scale);
  rows-or-columns layout (see above). Signs are free.
* **gzip_compression** - `compressed_data` must be bytes-like, a valid gzip stream (magic, deflate, CRC/size verified
  through zlib with bounded output, no truncation/trailing garbage) decompressing exactly to the plaintext, and not
  longer than `gzip.compress(plaintext, 9, mtime=0)` (the reference size, computed in the validator; exact, no slack).
* **kd_tree** - `indices` (nq x k, distinct, in range) / `distances` (nq x k, ascending). Each returned point must
  be among the k nearest: exact float64 distance <= k-th smallest + 3e-6*(|q|^2+|p|^2) in squared-distance terms
  (float32 round-off of the reference is <= 4e-7*(|q|^2+|p|^2), so true ties and float32-level near ties are
  interchangeable, everything else - e.g. approximate neighbours - is rejected). Reported distances must equal the
  true distances of the returned points (same tolerance), Euclidean or squared (see above).
* **kernel_density_estimation** - `log_density` list of nq floats, compared with an independent float64 brute-force
  log-sum-exp implementation (verified against sklearn on 160 generated instances) with 1e-7*(1+|v|) tolerance;
  all six kernels; exact zeros handled as described above; NaN/+inf rejected.
* **kmeans** - labels: N ints in [0,k), all k clusters non-empty (cluster names arbitrary). Cost = within-cluster
  SSE around the cluster means. Must be Lloyd-stable (reassigning points to the nearest cluster mean lowers the cost by
  <= 1e-4 relative; sklearn / converged Lloyd gives ~1e-16, 1-5 iterations or mini-batch give 5e-4..1e-2) and cost <=
  1.25 x best of 3 (1 for big instances) fixed-seed sklearn runs. k-means is NP-hard and a single sklearn run
  (the reference, unseeded) ends up to ~20% above the best of 15 runs on small instances, hence the generous factor;
  random/near-random labelings, wrong cluster counts and unconverged clusterings are rejected.
* **lasso** - w finite, shape (d,); objective `1/(2m)||y-Xw||^2 + 0.1||w||_1` <= optimum*(1+1e-6)+1e-12 where the optimum
  comes from sklearn coordinate descent with tol=1e-13 (the reference with default tol is within 1e-7 relative).
* **lu_factorization** - `{"LU": {P, L, U}}`: P a permutation matrix (entries 0/1 within 1e-9), L unit lower
  triangular (upper part <= 1e-12*max|L|), U upper triangular, `||P L U - A||_F <= 1e-9 ||A||_F`. Any valid pivoting
  (including none) accepted.
* **matrix_sqrt** - `{"sqrtm": {"X": ...}}` (complex numbers, complex objects or strings like "1+2j"): `||X X - A||_F <=
  1e-8 max(||A||, ||X||^2)` and X principal: within 1e-6 relative of `scipy.linalg.sqrtm(A)`, or (otherwise) all
  eigenvalues of X with real part >= -1e-7 (so the sign-flipped / wrong-branch roots are rejected).
* **max_flow_min_cost** - flow matrix f (n x n): 0 <= f <= capacity (1e-7), conservation at all nodes except s,t
  (1e-7*max cap), net outflow of s = net inflow of t = max flow value, and total cost == minimum cost over maximum
  flows (1e-6 relative, costs are integers). See the reference defect above.
* **minimum_spanning_tree** - `mst_edges` of `[u, v, w]`: distinct edges that exist in the graph with the right weight,
  acyclic, exactly n - #components edges (spanning forest if the graph is disconnected) and total weight equal to the
  optimum (1e-9). Ordering of the list and of the endpoints is *not* enforced (the sorted order is only "for
  consistency").
* **minimum_volume_ellipsoid** - X (d x d) symmetric (1e-6) and positive definite, Y (d,), every point with
  `|X a_i + Y| <= 1 + 1e-6`, reported `objective_value` = `-log det X` (1e-5), and `-log det X` (plus `d*log(m)` when the
  constraints are violated by up to 1e-6, m = max |X a_i + Y|) <= optimum + 1e-5*max(1,|opt|); optimum from the reference's CVXPY/Clarabel model (accurate to
  ~1e-8). Loose ellipsoids (slack in the constraints) are rejected because the objective is the volume.
* **ode_lotkavolterra** - [x, y] finite and > 0 and equal to a DOP853(1e-13) solution with 1e-6 relative (+1e-9
  abs) tolerance; an answer within the same tolerance of the reference RK45(1e-10) result is accepted too (the
  reference itself drifts ~1e-9 * t1/100 from the truth, so for large t1 it would otherwise fail).
* **ode_stiff_robertson** - 3 finite values, non-negative (-1e-12), sum = 1 (1e-6), componentwise within 1e-6
  relative (+1e-13 abs) of the reference Radau computation (checked against rtol=1e-13/atol=1e-18: the reference is
  accurate to ~1e-9 for all components). Solvers with rtol 1e-6..1e-9 are accepted, rtol 1e-4 is rejected.
* **pca** - V (n_components x n_features) orthonormal rows (1e-8) and `||(X - mean) V^T||_F^2 >= (1 - 1e-10) *
  sum of the top-k squared singular values`. Any orthonormal basis of the principal subspace is accepted. 1e-10 is
  tight enough to reject the uncentred SVD / sloppy randomised variants that are "almost right" on this data
  (near-exactly low-rank, relative loss 2e-9..8e-7) while float64 SVD/randomised-with-power-iterations results have 1e-15.
* **polynomial_mixed** - exactly `degree` finite complex numbers (complex, real, numpy or strings), sorted descending
  by real part then imaginary part (exact lexicographic order, or equal real parts within 1e-9 with imaginary parts
  descending) and correct: EITHER matched one-to-one with the reference roots (`np.roots`, single-thread BLAS as in the
  reference) within 1e-6*max(1,|r|) OR they reproduce the polynomial (coefficients of prod(x - r_i) within 1e-8
  relative, best of 4 factor orders). The second alternative accepts accurate roots for high degrees where the
  reference is inaccurate (the exact generating roots were accepted up to degree 150, the maximum I tried); the first guarantees the reference is
  accepted. Wrong, duplicated, shuffled or slightly perturbed (1e-4..1e-3) roots are rejected.
* **procrustes** - `{"solution": G}` with G orthogonal (`G^T G`, `G G^T` = I within 1e-8) and `||GA - B||_F^2 <=
  optimum + 1e-8 (||A||^2 + ||B||^2)`, optimum = `||A||^2 + ||B||^2 - 2 * nuclear_norm(B A^T)`. Reflections allowed.
* **psd_cone_projection** - `{"X": ...}` symmetric (1e-8*||A||), PSD (min eigenvalue >= -1e-8*||A||) and equal to the
  (unique) eigen-projection of A within 1e-8*max(||A||_F,1) (Frobenius).
* **qr_factorization** - `{"QR": {Q, R}}`, Q (m x k), R (k x p), k = min(m,p): `Q^T Q = I` (1e-8 entrywise), R upper
  triangular (below-diagonal <= 1e-10*||A||), `||QR - A||_F <= 1e-9 ||A||_F`. Sign choices free.
* **randomized_svd** - `{"U" (n x k), "S" (k,), "V" (m x k)}`; U, V orthonormal columns (1e-8), S >= 0 finite,
  `||A - U diag(S) V^T||_F <= (1 + 1e-5) * ||A - A_k||_F` (exact truncated SVD error), or <= (1 + 1e-6) x the reference
  randomized_svd error (only relevant for harder matrix types). Order of S not enforced, V must be m x k (not V^T).
  n_iter=1 with default oversampling passes, n_iter=0 / no oversampling / float32 outputs fail.
* **shortest_path_dijkstra** - `distance_matrix` n x n (lists with `None`, `inf`, or numpy arrays); unreachable pairs
  must be exactly None/inf, finite entries equal `scipy.sparse.csgraph.shortest_path(method='D', directed=False)`
  within 1e-9 relative; NaN rejected.
* **spectral_clustering** - labels: N ints with exactly `n_clusters` distinct values. No ground truth exists, so:
  sklearn `SpectralClustering(precomputed, kmeans)` is run with seeds 42 (the reference), 0, 1. If these three agree
  (ARI >= 0.95, i.e. the answer is well defined) the solution must agree with the reference partition (ARI >= 0.9)
  or have a strictly smaller normalised cut than all of them; otherwise (degenerate graphs: more connected components
  than clusters, near ties) normalised cut <= max(reference cut, 1.05*best + 0.01). Random labels, label noise,
  wrong cluster counts are rejected; other legitimate spectral variants / seeds are accepted.
* **tsp** - closed tour `[c, ..., c]` of n+1 ints visiting each city once; the origin may be any city (a cycle),
  length == optimum computed exactly with CP-SAT `AddCircuit` (integer distances, asymmetric allowed).
* **vertex_cover** - list of distinct in-range vertex indices (a set/tuple is also taken) that covers every edge and
  has exactly the minimum size (optimum by CP-SAT; matches the reference's SAT search on all tests).
