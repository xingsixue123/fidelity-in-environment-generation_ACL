# Validator decisions

- **capacitated_facility_location**: Requires a binary facility/assignment solution satisfying
  demand, capacity and `x_ij <= y_i` constraints. The reported objective must equal the objective
  recomputed from `x,y`, and must match the cvxpy/HIGHS MILP optimum within `1e-6` relative.
- **convex_hull**: Requires integer, distinct vertex indices in CCW order (first point not repeated)
  whose point set equals the scipy `ConvexHull` vertex set, with strictly convex turns and hull
  coordinates matching the input points to `1e-9` relative. Collinear extra vertices are rejected.
- **eigenvectors_real**: Requires real eigenvalues in non-increasing order, an orthonormal row set,
  and `A v_i = lambda_i v_i` for every pair within `1e-6` times the spectral norm of `A`.
- **gzip_compression**: Requires bytes that decompress exactly to the plaintext and whose gzip
  length is no larger than `gzip.compress(plaintext, compresslevel=9, mtime=0)`.
- **kd_tree**: Requires `(n_queries,k)` integer indices (distinct per row) and distances. Distances
  are accepted either as squared L2 (as produced by faiss) or as L2, consistently across the output,
  with `1e-4` relative plus `1e-6` absolute tolerance; reported distances must agree with the
  corresponding indexed point and with the true k smallest distances. Ties are allowed.
- **kernel_density_estimation**: Recomputes sklearn `KernelDensity(kernel,bandwidth).score_samples`
  and compares elementwise with `rtol=3e-5`, `atol=1e-8`. Matching `-inf` and matching NaN are
  accepted; NaN elsewhere, wrong infinities and finite mismatches are rejected.
- **kmeans**: Requires integer 0-based labels of length `n` using all `k` clusters. The within-cluster
  sum of squares must be within 1% of a deterministic sklearn KMeans reference (the graded custom
  solver was at most 0.97% worse), so label permutations and alternative near-optimal partitions pass.
- **lasso**: Requires a finite coefficient vector of the right length whose Lasso objective with
  `alpha=0.1` is no larger than the sklearn reference objective plus `1e-6` relative; any minimizer
  is therefore accepted.
- **lu_factorization**: Requires `P` a permutation matrix, `L` unit lower triangular, `U` upper
  triangular, and `||A-PLU|| <= 1e-6 * max(1,||A||)`.
- **matrix_sqrt**: Accepts complex/string complex input, requires `||X X - A|| <= 1e-6 * max(1,||A||)`
  and all eigenvalues of `X` to have non-negative real part (principal branch).
- **max_flow_min_cost**: Requires a non-negative flow within capacities, flow conservation at all
  non-source/sink nodes, and compares its value and cost with a networkx min-cost max-flow reference
  to `1e-6` relative.
- **minimum_spanning_tree**: Rejects a raw ndarray `mst_edges` (matching the graded behaviour), then
  checks that every listed edge exists with its exact input weight, that the edges are acyclic, form a
  spanning forest of the same components, and have total weight equal to the networkx MST/forest.
- **minimum_volume_ellipsoid**: Requires symmetric positive-definite `X`, `||X a_i + Y|| <= 1+1e-5`
  for all points, reported objective equal to `-logdet(X)`, and objective no larger than the
  cvxpy/CLARABEL optimum plus `1e-5` relative.
- **ode_lotkavolterra**: Recomputes `solve_ivp` RK45 with `rtol=atol=1e-10` and requires componentwise
  agreement within `1e-4` relative plus `1e-8` absolute.
- **ode_stiff_robertson**: Recomputes `solve_ivp` Radau with `rtol=1e-11`, `atol=1e-9`, requires
  non-negative components and componentwise agreement within `1e-4` relative plus `1e-8` absolute.
- **pca**: Requires an orthonormal `(n_components,n_features)` row set whose per-row captured
  variance matches the correspondingly ordered top eigenvalues of the centered covariance matrix
  within `1e-5` relative; this enforces both optimality and component ordering.
- **polynomial_mixed**: Requires the correct number of roots in descending `(real,imag)` order and a
  one-to-one match to `numpy.roots` within `1e-6` relative. Because the problem is ill-conditioned,
  both ordinary and single-threaded-BLAS `numpy.roots` results are accepted.
- **procrustes**: Requires an orthogonal `G` (`G^T G = G G^T = I` to `1e-6`) whose Frobenius objective
  is no larger than the SVD reference optimum plus `1e-6` relative.
- **psd_cone_projection**: Requires a symmetric `X` within `1e-6` relative Frobenius distance of the
  eigenvalue-clipped projection `sum max(lambda_i,0) u_i u_i^T`.
- **qr_factorization**: Requires the reduced shapes `Q:(n,n)`, `R:(n,n+1)`, orthonormal `Q` columns,
  upper-triangular `R`, and `||A-QR|| <= 1e-6 * max(1,||A||)`.
- **randomized_svd**: Requires correct shapes, non-negative descending `S`, orthonormal `U` and `V`
  columns, and a relative Frobenius reconstruction error of at most `0.15`; the graded fast solver's
  worst error was about `0.107`.
- **shortest_path_dijkstra**: Rebuilds the CSR graph and compares against scipy Dijkstra APSP with
  `1e-6` relative tolerance. `None` or infinity is accepted for unreachable pairs; NaN is rejected.
- **spectral_clustering**: Requires integer labels using exactly `n_clusters` clusters, ARI and NMI
  both at least `0.5` against sklearn `SpectralClustering(random_state=42)`, and rejects labels that
  nearly equal a trivial row-argmax clustering (ARI/NMI `>=0.985`).
- **tsp**: Requires a closed tour that visits every city exactly once and has length equal to the
  CP-SAT optimum (accepts any rotation/orientation of an optimal cycle).
- **vertex_cover**: Requires a duplicate-free valid cover and checks that its size equals the exact
  minimum computed by a pysat cardinality binary search.
