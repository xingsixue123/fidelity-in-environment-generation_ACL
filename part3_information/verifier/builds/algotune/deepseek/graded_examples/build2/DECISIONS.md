# Validator decisions

All validators catch exceptions and return `False` for malformed input.  Numeric
answers are accepted when they match the reference solution (or an equivalent
correct answer) within the stated tolerance.

- `capacitated_facility_location`: checks binary open/assignment matrices, exact
  customer coverage, capacity and `x <= y` constraints, consistency of the reported
  objective, and that the objective is at least as good as the MILP reference
  (relative tolerance `1e-5`).
- `convex_hull`: hull indices must index the input points, `hull_points` must equal
  those coordinates exactly (atol `1e-9`), and the polygon must be strictly convex
  CCW with every input point on/inside it (slack `1e-8`).
- `eigenvectors_real`: checks descending eigenvalues, unit/orthogonal eigenvectors
  (`1e-6`), the residual `A v = lambda v`, and reconstruction (`1e-6`).  Signs and
  any order among numerically tied eigenvalues are accepted.
- `gzip_compression`: requires a real gzip stream that decompresses byte-for-byte to
  the plaintext and whose length is no larger than the deterministic reference
  (`gzip.compress(..., 9, mtime=0)`).
- `kd_tree`: checks integer indices, ascending distances, that each returned pair has
  the correct squared L2 distance, and that the returned distances are the k smallest
  distances (rtol `1e-4` to allow float32/faiss).
- `kernel_density_estimation`: recomputes sklearn KDE log-densities and compares with
  rtol `2e-5`, atol `1e-8`; matching `+/-inf` and reference-matching `NaN` patterns are
  accepted.
- `kmeans`: labels must be integers in `[0,k)` using all k clusters; inertia must be
  within 2% of a deterministic sklearn KMeans baseline (`random_state=0`, one init).
- `lasso`: coefficient vector length/finiteness and the Lasso objective
  (`alpha=0.1`, no intercept); objective may not exceed the sklearn reference by more
  than `1e-5` relative.
- `lu_factorization`: `P` is a permutation matrix, `L` unit lower triangular, `U`
  upper triangular, and `P L U = A` (rtol `1e-6`, atol `1e-8*scale`).
- `matrix_sqrt`: `X X = A` (rtol `1e-6`) and the eigenvalues of `X` have non-negative
  real parts (principal root).  Both complex objects and strings parseable as complex
  numbers are accepted.
- `max_flow_min_cost`: checks capacities/non-negativity, conservation, the maximum
  flow value, and that the true cost is no worse than the reference solver's flow.
  (The reference builds a `cost` attribute while networkx reads `weight`, so strict
  true min-cost equality would reject the reference itself.)
- `minimum_spanning_tree`: edges must exist in the graph with matching weights, form a
  spanning forest of the same components, and have total weight no larger than the
  networkx reference (rtol `1e-6`).  Any tie-breaking MST and edge orientation is OK.
- `minimum_volume_ellipsoid`: `X` symmetric positive definite, all points satisfy
  `||X a + Y|| <= 1 + 1e-6`, `objective = -log det X`, and the objective is no worse
  than the CVXPY reference (rtol `1e-4`).
- `ode_lotkavolterra`: recomputes the final state with RK45 (`rtol=atol=1e-10`) and
  requires allclose at rtol `1e-4`, atol `1e-8`, with non-negative populations.
- `ode_stiff_robertson`: recomputes with Radau (`rtol=1e-11`, `atol=1e-9`) and requires
  allclose at rtol `1e-4`, atol `1e-8`, with non-negative concentrations.
- `pca`: rows of `V` must be orthonormal and, in order, capture the same per-component
  energies as sklearn PCA on the centered data (rtol `1e-4`).  This accepts sign flips
  but rejects reordering of the principal components.
- `polynomial_mixed`: roots must be sorted by descending `(real, imag)`, and match the
  `np.roots` reference as a multiset within rtol `1e-6` / atol `1e-8` (near-degenerate
  roots may be ordered differently by a correct solver).
- `procrustes`: `G` must be orthogonal (`1e-6`) and attain an objective no worse than
  the SVD optimal Procrustes cost.
- `psd_cone_projection`: `X` must be symmetric and PSD within loose numerical slack and
  match the clipped-eigenvalue projection elementwise (rtol `1e-6`, atol `1e-8`).
- `qr_factorization`: reduced shapes, `Q^T Q = I`, `R` upper triangular, and `Q R = A`
  (rtol `1e-6`).
- `randomized_svd`: checks shapes, non-negative descending singular values, orthonormal
  `U`/`V`, and a loose approximation-quality bound (for the default low-rank instances
  the residual must be at most half of `||A||_F`; other types are compared to the
  optimal rank-k residual).
- `shortest_path_dijkstra`: requires the documented list-of-lists output (numpy arrays
  are rejected), `None`/`+inf` for unreachable pairs, and agreement with scipy Dijkstra
  all-pairs distances (rtol `1e-6`, atol `1e-8`).
- `spectral_clustering`: labels are integers in `[0,k)` using all k clusters, and must
  have ARI and NMI at least `0.5` versus sklearn spectral clustering.  Candidate labels
  that reproduce the trivial `argmax`-of-similarity-columns heuristics (ARI/NMI/match
  `>= 0.985`) are rejected as gaming.
- `tsp`: the tour must start/end at 0 and visit every city exactly once; its integer
  cost must be no greater than the CP-SAT optimal cost.
- `vertex_cover`: indices must be unique and in range, every edge must be covered, and
  the cover size must be no larger than the SAT-computed minimum cover size.
