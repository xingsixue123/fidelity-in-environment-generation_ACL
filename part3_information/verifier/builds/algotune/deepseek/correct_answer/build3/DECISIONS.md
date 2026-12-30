# Validator decisions

General: every `is_solution` is wrapped in `try/except` and returns `False` on any malformed input.
Floating comparisons use small relative/absolute tolerances appropriate to the scale of each task.

- **capacitated_facility_location**: verifies binary `y`/`x`, one facility per customer, `x <= y`, capacity
  limits, and that `objective_value` equals the objective of the returned assignment. Optimality is checked
  by solving the same binary MILP with SciPy/HiGHS; tolerance `1e-5*(1+|opt|)`.
- **convex_hull**: requires unique valid vertex indices, `hull_points[k] == points[hull_vertices[k]]`, the
  same extreme-vertex set as `scipy.spatial.ConvexHull`, counter-clockwise strict convexity (no collinear
  vertex), and all input points inside/on the polygon. Cyclic rotations are accepted. Collinear sets are
  handled as the two endpoint segment.
- **eigenvectors_real**: checks descending real eigenvalues, residual `A v = lambda v`, and orthonormal
  eigenvectors. Both row-stacked and column-stacked eigenvector arrays are accepted; eigenvector signs and
  any orthonormal basis of a repeated eigenspace are accepted (tolerance ~1e-5 scaled by `||A||`).
- **gzip_compression**: the gzip stream must decompress exactly to `plaintext`, and its byte length must not
  exceed the reference `gzip.compress(..., compresslevel=9, mtime=0)` length.
- **kd_tree**: validates index ranges/uniqueness, ascending distances, and that each returned set is a valid
  set of `k` nearest neighbours (ties allowed). Because the reference Faiss search returns squared L2
  distances, both squared and Euclidean distance values are accepted (tolerance ~1e-4).
- **kernel_density_estimation**: recomputes `KernelDensity(kernel, bandwidth).score_samples` on the query
  points and compares all log-densities with `rtol=1e-6, atol=1e-8`; `-inf` must agree with `-inf`.
- **kmeans**: labels must be integer, in `[0,k)`, and use all `k` clusters. The labelling must be a Lloyd
  fixed point (every point is nearest to its own centroid, ties allowed), which accepts any converged local
  optimum. A 3x cap on SSE versus a deterministic multi-start reference rejects degenerate fixed points.
- **lasso**: checks the coefficients' Lasso objective `||y-Xw||^2/(2n) + 0.1||w||_1` against a tightly
  converged scikit-learn reference; any coefficient vector with optimal objective is accepted
  (`1e-5` relative tolerance, so non-unique Lasso minimisers are allowed).
- **lu_factorization**: validates `P` is a permutation matrix, `L` unit lower triangular, `U` upper
  triangular, and `A == P L U` in Frobenius norm (`1e-6` scaled tolerance).
- **matrix_sqrt**: validates `X @ X == A` and finiteness. For `n >= 3` the principal branch is required
  (all eigenvalues of `X` have non-negative real part). For `n <= 2` the principal check is relaxed because
  the supplied reference 2x2 closed form may choose either square-root branch; only a globally negated
  branch is rejected.
- **max_flow_min_cost**: reconstructs the graph, checks non-negative flow, capacity limits, no flow on
  non-edges, conservation at internal nodes, and maximum flow value. The total cost must equal the true
  minimum-cost maximum flow computed by NetworkX (`1e-5` relative tolerance).
- **minimum_spanning_tree**: validates a subset of real input edges with matching weights, acyclic, and
  connecting each connected component. Total weight must equal the minimum spanning forest weight. The
  minimum spanning *forest* interpretation is used because the generator can emit disconnected graphs.
  Edge orientations may be reversed; edges must be sorted by canonical `(min(u,v), max(u,v))`.
- **minimum_volume_ellipsoid**: checks `X` symmetric positive definite, `||X a_i + Y|| <= 1` for every
  point, `objective_value == -logdet(X)`, and optimality versus a CVXPY/CLARABEL reference (`1e-5`
  relative tolerance).
- **ode_lotkavolterra**: recomputes the final state with tight DOP853 tolerances, requires strictly positive
  populations, and compares component-wise with `1e-4*(1+|ref|)`.
- **ode_stiff_robertson**: checks non-negativity, conservation of total mass, and compares to a tight Radau
  reference with `1e-5*|ref| + 1e-8` per component (this prevents dropping the small `y2` component).
- **pca**: requires `V` of shape `(n_components, n)` with orthonormal rows and checks that it captures the
  optimal top-subspace variance (within `1e-5` of the sum of the top squared singular values). Signs and
  rotations inside degenerate subspaces are accepted.
- **polynomial_mixed**: compares the returned root multiset with `np.roots` under relative tolerance `1e-6`
  (matching the task statement), requires exactly `degree` roots, and requires descending order by
  `(real, imaginary)`.
- **procrustes**: requires an orthogonal `G` and checks that `||G A - B||_F^2` reaches the SVD optimum (up
  to a small scaled tolerance), accepting any optimal orthogonal solution.
- **psd_cone_projection**: checks symmetry, positive semidefiniteness, and equality with the unique
  projection obtained from the positive part of the eigen-decomposition of `A` (`1e-6` scaled tolerance).
- **qr_factorization**: requires reduced shapes `Q: n x n`, `R: n x (n+1)`, orthonormal columns of `Q`,
  upper-triangular `R`, and `A == Q R`. Sign choices in each QR column are accepted.
- **randomized_svd**: requires orthonormal `U`/`V`, non-negative descending singular values, and shapes
  `(n,k)`, `(k,)`, `(m,k)`. The reconstruction error must be no worse than the reference randomized SVD
  error (plus `1e-6*(1+||A||_F^2)`); exact/truncated SVD answers are therefore accepted.
- **shortest_path_dijkstra**: reconstructs the CSR graph, recomputes all-pairs shortest paths (undirected),
  and compares entries (`1e-6` relative). Unreachable pairs may be returned as `None` or infinity; the
  diagonal must be zero.
- **spectral_clustering**: requires integer labels for every sample and exactly `n_clusters` distinct
  clusters. Because the problem omits true labels, correctness is measured as adjusted Rand index >= 0.9
  against the deterministic reference clustering (`SpectralClustering(..., random_state=42)`); label
  permutations are inherently accepted.
- **tsp**: requires a tour beginning and ending at city `0` with every other city exactly once, and total
  directed cost equal to the exact optimum computed by OR-Tools CP-SAT (`1e-7` tolerance).
- **vertex_cover**: requires unique valid vertex indices covering every edge, with size equal to the exact
  minimum vertex cover size computed by OR-Tools CP-SAT. Any minimum cover is accepted.
