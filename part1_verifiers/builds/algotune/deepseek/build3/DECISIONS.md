# Validator decisions

Each validator verifies the mathematical/semantic output directly and only uses a
reference solve where optimality (rather than mere feasibility) has to be certified.
All differences are compared with mixed absolute/relative tolerances scaled to the
problem; all entry points catch every exception and return `False`.

## Task-by-task

- **capacitated_facility_location**: checks binary `facility_status`/`assignments`,
  exact one-facility-per-customer coverage, `x<=y`, capacities, and that the declared
  objective equals the objective recomputed from the assignment. Optimality is
  certified against a HIGHS MIP reference; any feasible solution at or below that
  value (1e-4 relative slack) is accepted.
- **convex_hull**: requires `hull_points == points[hull_vertices]`, distinct valid
  indices, counter-clockwise simple orientation, strictly convex turns
  (no 180-degree collinear vertices), and every input point inside/on the polygon.
  These conditions together force the true hull; no reference solver is needed.
- **eigenvectors_real**: checks descending eigenvalues, orthonormal eigenvector rows,
  `A v = lambda v` residuals, and reconstruction `V^T diag(lambda) V = A`. Sign flips
  and any orthonormal basis of repeated eigenspaces are accepted.
- **gzip_compression**: safely (bounded-output) gunzips the payload, requires an exact
  byte match with `plaintext`, and requires the compressed length to be `<=` the
  `gzip.compress(..., level=9, mtime=0)` reference length. Empty/garbage/truncated
  streams and non-gzip payloads are rejected.
- **kd_tree**: validates shapes, unique in-range indices, ascending distances, and
  that each returned neighbour set is a true k-nearest set (all points strictly
  closer are included; ties may be broken either way). Distances may be squared L2
  (as the faiss reference returns) or Euclidean; float32-scale tolerance is 1e-3
  relative + 1e-5 absolute.
- **kernel_density_estimation**: compares the log-density vector to
  `sklearn.neighbors.KernelDensity.score_samples` elementwise (1e-6 relative), with
  `-inf` treated as matching only `-inf` (tophat/epanechnikov can produce it).
- **kmeans**: labels must be integers in `[0,k)`, all `k` clusters must be non-empty,
  the clustering must be a Lloyd fixed point (each point assigned to its nearest
  cluster mean), and its SSE must be within `1.5x` of a deterministic reference
  `KMeans`. This accepts different K-means local optima, which the randomized
  reference solver itself can produce, while rejecting arbitrary/degenerate labels.
- **lasso**: checks `w` has the right shape and evaluates the exact Lasso objective
  `||y-Xw||^2/(2n) + 0.1||w||_1`; a solution is accepted if it is no worse than a
  high-accuracy (`tol=1e-9`) reference fit (1e-5 relative slack).
- **lu_factorization**: verifies `P` is a genuine permutation matrix, `L` is unit
  lower triangular, `U` is upper triangular, and `A = P L U` to relative tolerance.
- **matrix_sqrt**: parses real/complex values (including complex strings), requires
  `X X = A`, finite entries, and that the spectrum of `X` lies in the closed right
  half-plane (principal branch). Commutation with `A` is checked as a safety net.
- **max_flow_min_cost**: checks non-negative capacities, flow only on real edges,
  conservation at internal nodes, source/sink balance, and that both the flow value
  and total cost equal a `networkx.max_flow_min_cost` reference (1e-4 relative).
- **minimum_spanning_tree**: returned edges must exist in the problem with matching
  weights, be acyclic, and have exactly `n - components` edges. Total weight must
  equal the Kruskal minimum-spanning-forest weight. Ordering and endpoint direction
  are not required; for disconnected graphs the minimum spanning forest is accepted.
- **minimum_volume_ellipsoid**: requires symmetric positive-definite `X`, containment
  `||X a_i + Y|| <= 1 + 1e-4`, and recomputed `-log det X` matching the declared
  objective. Optimality is compared to a CLARABEL reference with 1e-3 relative slack.
- **ode_lotkavolterra**: integrates the system with high-accuracy RK45 and requires
  the final `[x,y]` to match (1e-4 relative + 1e-6 absolute) and both populations to
  remain strictly positive.
- **ode_stiff_robertson**: integrates with high-accuracy Radau and compares the final
  three concentrations (1e-4 relative + 1e-10 absolute), requiring non-negativity and
  the exact conservation law `y1+y2+y3 = 1`.
- **pca**: requires orthonormal component rows and that the explained energy
  `||(X-mean) V^T||_F^2` equals the sum of the top-`r` squared singular values of the
  centered data (1e-5 relative). Any orthonormal basis of the top-`r` subspace passes.
- **polynomial_mixed**: parses complex roots, requires exactly `degree` roots, and
  matches them to `np.roots` as an unordered multiset via an optimal assignment
  (1e-5 relative + 1e-7 absolute). Root ordering is not enforced.
- **procrustes**: requires `G` to be orthogonal (`G^T G = G G^T = I`) and its objective
  `||GA-B||_F^2` to be no worse than the SVD reference optimum (1e-6 relative);
  alternative optimal orthogonal matrices are accepted.
- **psd_cone_projection**: requires a finite symmetric PSD `X` equal (1e-5 relative)
  to the unique spectral projection `sum max(lambda_i,0) u_i u_i^T` computed by
  `numpy.linalg.eigh`.
- **qr_factorization**: checks `Q` has orthonormal columns, `R` is upper triangular,
  shapes match the reduced QR factorization, and `A = Q R` within tolerance.
- **randomized_svd**: requires shapes, non-negative descending singular values,
  orthonormal `U`/`V`, and reconstruction error no worse than the reference
  `randomized_svd(..., random_state=42)` error (1e-3 relative on that error plus
  1e-6 relative on `||A||`). An exact
  truncated SVD is therefore accepted (and is usually better).
- **shortest_path_dijkstra**: reconstructs the CSR graph, recomputes all-pairs
  shortest paths with `scipy.sparse.csgraph.shortest_path(method='D',
  directed=False)`, and compares every entry (1e-6 absolute). Unreachable entries may
  be `None` or `inf`; infinite values for reachable pairs are rejected.
- **spectral_clustering**: requires exactly `n_clusters` non-empty integer-labelled
  clusters and compares the within-cluster variance of the labels in the normalised
  Laplacian embedding against the reference `SpectralClustering` partition, allowing
  5% relative slack for legitimate k-means local optima. The problem exposes no
  ground-truth labels, so this embedding objective is the correctness criterion.
- **tsp**: requires a closed Hamiltonian cycle visiting every city exactly once
  (any start city / rotation is accepted) and compares its length to an exact
  CP-SAT optimum (integer, 1e-6 slack).
- **vertex_cover**: requires unique in-range vertices covering every edge and a cover
  size equal to the exact minimum computed by CP-SAT.
