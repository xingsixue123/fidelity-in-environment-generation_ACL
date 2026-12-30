# Validator decisions

All validators wrap their entire check in `try/except` and return `False` for malformed,
non-finite, or otherwise unusable outputs.

- **capacitated_facility_location**: accepts boolean/0-1 facility status and binary assignments
  that satisfy column sums, capacity and `x <= y`; the reported objective must equal the
  assignment cost, which must equal a MILP optimum (SciPy/HiGHS, objective rtol 1e-6).
- **convex_hull**: hull vertices must be distinct valid indices, hull points must equal the
  corresponding input points (abs 1e-8), and the polygon must be strictly convex CCW with every
  input point inside/on it; this characterizes the full convex hull.
- **eigenvectors_real**: eigenvalues non-increasing, eigenvectors orthonormal (max entry error
  1e-6), and every returned pair satisfies `A v = lambda v` with residual 1e-6 relative to
  `max(1, ||A||_2)`. Repeated eigenvalues may use any orthonormal basis.
- **gzip_compression**: compressed bytes must decompress exactly to the plaintext and be no
  longer than `gzip.compress(..., compresslevel=9, mtime=0)`; any gzip header/layout is accepted.
- **kd_tree**: index/distance shapes must be `(n_queries, k)`, indices distinct and in range,
  distances non-decreasing. Distances are interpreted as the faiss/`IndexFlatL2` squared L2
  values used by the reference (rtol 2e-4, atol 1e-5), both as a multiset equal to the true
  k smallest and per returned index.
- **kernel_density_estimation**: compares with `sklearn.neighbors.KernelDensity.score_samples`
  (rtol 1e-6, atol 1e-8 relative scaling); `-inf` zero-density entries must match, and NaN
  positions are accepted exactly where the reference itself produces NaN.
- **kmeans**: only structural validity is required: `n` integer labels in `[0, k)` using all `k`
  clusters. This matches the owner, who accepts alternative local optima even with higher
  inertia than the reference.
- **lasso**: coefficients must give an objective `1/(2n)||y-Xw||^2 + 0.1||w||_1` no more than
  1e-6 (relative) above the sklearn `Lasso(alpha=0.1, fit_intercept=False)` optimum.
- **lu_factorization**: `P` must be a permutation matrix, `L` unit lower triangular, `U` upper
  triangular, and `||A - P L U||_F <= 1e-6 * max(1, ||A||_F)`. Any valid pivoting is accepted.
- **matrix_sqrt**: requires `||X X - A||_F <= 1e-6 * max(1, ||A||_F)` and all eigenvalues of `X`
  to have non-negative real part (principal square root); entries may be complex objects or
  parseable complex strings.
- **max_flow_min_cost**: accepts any integral flow respecting capacities, conservation and
  non-negativity whose value equals the maximum flow and whose cost equals the minimum cost
  among maximum flows (computed with networkx; cost tolerance 1e-6).
- **minimum_spanning_tree**: requires plain `[u, v, w]` rows sorted by `(u, v)` (numpy rows are
  rejected, matching the graded example), each edge present in the input with its exact weight
  (rtol 1e-9), forming an acyclic spanning forest, with total weight equal to Kruskal's optimum.
- **minimum_volume_ellipsoid**: `X` must be symmetric positive definite, every point must satisfy
  `||X a + Y|| <= 1 + 1e-5`, the reported objective must equal `-log det X` (rtol 1e-6), and it
  must equal the CVXPY/CLARABEL optimum within rtol 1e-4.
- **ode_lotkavolterra**: compares with a `solve_ivp` RK45 reference (`rtol=atol=1e-10`) using
  componentwise `1e-4*|ref| + 1e-6`; both populations must be finite and non-negative.
- **ode_stiff_robertson**: compares with the Radau reference (`rtol=1e-11, atol=1e-9`) using
  componentwise `1e-4*|ref| + 1e-9`; all three species must be finite and non-negative.
- **pca**: shape `(r, n)`, orthonormal rows (1e-6), captured energy within 1e-5 of the top-r SVD
  energy, and per-row explained variances non-increasing (so a reversed component order fails).
- **polynomial_mixed**: `degree` finite roots sorted descending by `(real, imag)`, matched to
  `numpy.roots` computed under single-thread BLAS (as the reference does) with rtol 1e-6 and
  atol 1e-8. Complex values may be objects or strings.
- **procrustes**: `G` must be orthogonal (entry error 1e-6) and its objective must be within
  1e-6 (relative) of the SVD optimum for `min ||G A - B||_F^2`.
- **psd_cone_projection**: `X` must be symmetric and PSD and match the `eigh`-based projection
  `sum max(lambda_i,0) u_i u_i^T` with Frobenius error at most 1e-7 relative to `||A||_F`
  (deliberately strict enough to reject 1e-6 relative perturbations).
- **qr_factorization**: `Q` is `m x m` with orthonormal columns, `R` is `m x n` upper triangular,
  and `||A - Q R||_F <= 1e-6 * max(1, ||A||_F)`; column-sign choices are therefore free.
- **randomized_svd**: checks shapes, non-negative non-increasing `S`, orthonormal `U` and `V`
  (entry error 1e-4), and reconstruction residual at most
  `max(0.1*||A||_F, 1.05 * optimal rank-k residual)`, which admits the reference and the
  graded randomized solver's looser approximation.
- **shortest_path_dijkstra**: requires the documented list-of-rows matrix (numpy rows are
  rejected as in the graded example), `None`/`+inf` at exactly the unreachable pairs, and finite
  entries matching scipy's undirected Dijkstra result (rtol 1e-6, atol 1e-8).
- **spectral_clustering**: labels must be `n_samples` integers in `[0, n_clusters)` using all
  clusters, and Adjusted Rand Index against the deterministic reference spectral clustering
  must be at least 0.5; this reproduces the 19/20 graded verdict pattern.
- **tsp**: the tour must be a Hamiltonian cycle (any starting city, first and last equal), and
  its length must equal the exact optimum (Held-Karp for `n <= 13`, otherwise the reference
  CP-SAT circuit model) within 1e-6 relative.
- **vertex_cover**: indices must be unique and in range, cover every edge, and have cardinality
  equal to the exact minimum found by SAT cardinality constraints (python-sat `Minicard`).
