# Validator decisions

All validators: `is_solution(problem, solution) -> bool`, never raise (any exception -> False), deterministic, self-contained
(numpy / scipy / sklearn / cvxpy / networkx / ortools only; `threadpoolctl` is used if importable to force single-threaded BLAS,
because multi-threaded LAPACK on this machine was ~200x slower for n~100 matrices). Malformed outputs (wrong type, shape, NaN/inf,
strings, missing keys) are rejected. Numpy arrays, nested lists and tuples are accepted wherever the description says "array"/"list".

- **capacitated_facility_location** - Needs dict with objective_value / facility_status (0/1 or bool) / assignments (n x m, 0/1 up to 1e-6).
  Checks each customer served exactly once, x_ij <= y_i, capacity, reported objective == f.y + c.x (rel 1e-6), and cost <= optimum*(1+1e-4)
  where the optimum is re-solved independently with scipy `milp` (HiGHS, MIP gap 1e-4 = same accuracy as the reference).
- **convex_hull** - hull_vertices distinct valid indices, hull_points equal to those points (1e-9), strictly convex CCW polygon (no collinear
  or duplicate vertices; exact rational test when the float cross product is within its error bound), all points inside/on boundary (1e-12).
  Any starting vertex accepted (cyclic rotation); clockwise, repeated first point, extra interior/collinear points rejected.
  Fast path: identical to Qhull's hull up to rotation.
- **eigenvectors_real** - (eigenvalues, eigenvectors) pair of length 2. Eigenvectors are the ROWS (as in the reference and the "array of n
  eigenvectors" wording; the description's example output is column-oriented, I followed the reference). Checks descending eigenvalues
  (1e-10 slack), orthonormal rows (1e-8), residual ||A v - lam v|| <= 1e-8*scale. Any orthonormal basis in degenerate eigenspaces, any sign.
- **gzip_compression** - compressed_data bytes must be a valid gzip stream (zlib checks CRC/length), decompress exactly to plaintext (bounded
  output), and be no longer than `gzip.compress(plaintext, 9, mtime=0)`. Concatenated members allowed; trailing garbage rejected.
- **kd_tree** - indices (n_q x k) distinct and valid, ordered by non-decreasing distance, and the k-th returned neighbour not farther than the true
  k-th nearest neighbour (float32-noise tolerance 2e-6*(|q|^2+|p|^2), so ties/near ties either way). distances accepted as true Euclidean OR squared
  Euclidean (the reference faiss returns squared) - one convention for the whole array - consistent with the returned indices.
- **kernel_density_estimation** - log_density vector of length n_query. Entry-wise match (1e-6 abs + 1e-7 rel) to the reference sklearn value OR to an
  exact brute-force float64 log-sum-exp (sklearn's tree pruning is off by up to ~10 nats at queries where the density is < e^-60, so both are
  accepted). -inf must match -inf; NaN only where sklearn itself returns NaN (cosine kernel in dims >= 4); +inf rejected.
- **kmeans** - labels ints in [0,k). k-means cost (means of the assigned clusters) must be <= 1.08 x best cost of a validator-side KMeans(n_init=3).
  Reference is an unseeded single sklearn run whose cost varies by a few %; 8% accepts ~99% of reference runs, rejects random/constant labels and
  grossly bad local optima (+15..40%). Label names/permutation irrelevant.
- **lasso** - w finite, length d; objective (1/2m)||y-Xw||^2 + 0.1||w||_1 must be <= (rigorous dual lower bound from a tight coordinate-descent solve)
  + 1e-5 * f(0). Reference is ~1e-9 off; crude/truncated solutions rejected. No intercept.
- **lu_factorization** - {"LU": {P, L, U}}: P is a 0/1 permutation matrix, L unit lower triangular, U upper triangular (1e-9 noise), ||A-PLU||_F <= 1e-9 ||A||_F.
  Any pivoting strategy accepted.
- **matrix_sqrt** - X entries may be python/numpy complex, reals or strings like "1+2j". Needs ||X@X - A||_F <= 1e-8||A||_F and all eigenvalues of X with
  Re >= -1e-9*max(1,||X||) (principal root; unique for generic A). -X, other branches, transpose, empty output rejected.
- **max_flow_min_cost** - flow matrix: 0 <= f <= cap (so zero on non-edges), conservation at all nodes except s,t, net out of s == net into t == max flow value,
  and total cost == min cost among max flows (networkx; LP fallback for non-integral data). Fractional flows allowed (1e-6).
- **minimum_spanning_tree** - every output edge must be an input edge with that weight (either orientation), no repeats, acyclic, same components as the
  input graph (spanning forest if disconnected, as networkx returns) and total weight == Kruskal weight (1e-9). Output ordering / (u,v) orientation not enforced.
- **minimum_volume_ellipsoid** - X symmetric (1e-6 rel) positive definite, |X a_i + Y| <= 1+1e-6, reported objective == -logdet X (1e-5), and -logdet X <=
  optimum + 1e-5(1+|opt|) with optimum re-solved by cvxpy/Clarabel. Using the true -logdet X (not only the reported value) prevents lying about the objective.
- **ode_lotkavolterra** - [x,y] positive, each within 1e-5 relative (+1e-9 abs) of a DOP853 rtol=atol=1e-12 integration (reference RK45 is within ~3e-7 even for t1=500).
- **ode_stiff_robertson** - [y1,y2,y3] each within 1e-5 relative (+1e-14) of a BDF (analytic Jacobian, rtol 1e-12, atol 1e-18) solution. Relative test on y2 (~1e-6)
  is deliberate so that answers which ignore y2 are rejected; the reference is ~1e-9 relative accurate on all components.
- **pca** - V of shape (n_components, d), rows orthonormal (1e-6), captured variance ||(X-mean)V^T||_F^2 >= optimum*(1-1e-5) (optimum = top-k eigenvalues of the
  centered Gram matrix). Any basis/sign/order of the optimal subspace accepted.
- **polynomial_mixed** - n complex roots (n = degree). Sorted: real parts non-increasing (1e-9 slack), imag non-increasing where real parts are exactly equal. Matches
  (optimal assignment, |z-r| <= 1e-6 max(1,|r|)) either the reference np.roots result or the true roots of the given float coefficients (Aberth iteration in
  40+2n digit decimal arithmetic; np.roots is inaccurate by >1e-6 for degree >= ~25, so accurate answers must pass too).
- **procrustes** - {"solution": G}, G orthogonal (1e-7) and ||GA-B||_F^2 <= closed-form optimum + 1e-8(||A||^2+||B||^2). Perturbations ~1e-3..1e-5 rejected.
- **psd_cone_projection** - {"X"}: real (or complex with ~0 imaginary part), symmetric (1e-8), PSD (>= -1e-8*scale), and ||X - X*||_F <= 1e-6 max(1,||X*||)
  where X* is the eigen-decomposition projection (unique).
- **qr_factorization** - {"QR": {Q, R}}: Q^T Q = I (1e-8), R upper triangular (1e-8*scale below the diagonal), ||A-QR||_F <= 1e-9||A||_F. Any sign convention.
  Shapes must be consistent (for the n x (n+1) input this means Q n x n, R n x (n+1)).
- **randomized_svd** - U (n,k), S (k,), V (m,k) (V, not V^T), orthonormal columns (1e-6), S non-negative and non-increasing, and reconstruction error^2 - best-rank-k
  error^2 <= max(1e-6||A||_F^2, 100 x the reference sklearn randomized_svd excess). Exact truncated SVD and reference-quality randomized SVDs pass; one-pass sloppy
  approximations, rescaled S, wrong subspaces fail (on default low-rank instances; flat-spectrum matrix types are inherently loose).
- **shortest_path_dijkstra** - distance_matrix n x n, None or inf for unreachable (reachability must match exactly), finite entries equal to scipy
  `shortest_path(method="D", directed=False)` (1e-9). NaN or strings rejected.
- **spectral_clustering** - The generated problem has no true_labels, so quality is judged by normalised cut: labels must be integers with exactly min(k,n) distinct values,
  optional "n_clusters" must equal k, and Ncut(labels) <= 1.10 x Ncut(reference sklearn SpectralClustering, random_state 42) + 1e-9 (other seeds / assign_labels variants
  land within ~7%). Weak spot: on near-uniform similarity matrices (no structure) even random labels satisfy this (6/42 test instances).
- **tsp** - closed tour [c0,...,c_{n-1},c0] visiting all cities once; any start city accepted. Length must equal the optimum from an independent CP-SAT circuit model (exact for integer matrices).
- **vertex_cover** - list of distinct valid indices, every edge covered, and size == n - (maximum independent set), the latter computed exactly by a bitset branch & bound max-clique on the complement graph.
