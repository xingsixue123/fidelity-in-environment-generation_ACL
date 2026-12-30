# Validator decisions

General conventions (all 25 validators)
- `is_solution` wraps everything in `try/except` and returns a plain `bool`. It never mutates `problem` or `solution`.
- Numeric output can be a list, tuple, numpy array, or a mix of these. Entries must be real numbers (Python or numpy;
  complex where the task needs it). Strings, `None`, NaN and ±inf are rejected unless the task gives them a meaning:
  `None`/inf for unreachable pairs in shortest paths, −inf for zero KDE density, and `"1+2j"`-style strings for
  matrix_sqrt. Shapes must match the description exactly.
- Precision policy for tasks with a unique numerical answer (linear algebra): double precision is expected. Every
  double-precision algorithm I tried has errors of about 1e-15–1e-12. Tolerances are therefore set around 1e-8
  (relative), which also rejects float32 shortcuts (errors ≳ 3e-8). For iterative or approximate references (ODEs,
  lasso, MVEE, MIP, randomized SVD), each tolerance is calibrated against the reference's measured error, with a
  wide margin.
- NP-hard or optimisation tasks are checked against an optimum (or bound) that the validator computes itself. A copy
  of the reference output is never trusted blindly. The validator re-solves with the reference's own solver class
  and parameters, or a tighter/faster equivalent, and stays within roughly one to two reference solves of time.
- Where the description, the generator and the reference disagree, I followed the description unless the reference
  behaviour is itself a legitimate reading. Each such case is spelled out below.

## Per task

- **capacitated_facility_location**: Checks:
  - y and x are binary (within 1e-6).
  - Every customer is assigned to exactly one open facility.
  - Capacities hold, with 1e-9 relative slack.
  - The reported objective matches the cost of the submitted assignment within 1e-6 relative.
  - The cost is ≤ OPT·(1+1e-4), where OPT is the MIP solved by HiGHS (`scipy.optimize.milp`) with its default 1e-4
    gap, which is the reference's own optimality guarantee.
- **convex_hull**: Indices must be distinct and valid, and `hull_points` must equal `points[hull_vertices]` within
  1e-9·extent. The polygon must be counter-clockwise, simple (total turning 2π) and strictly convex. Collinear
  boundary points (an angle of exactly 180°) are rejected unless Qhull itself lists the vertex. Every input point must
  lie inside the polygon within 1e-9·extent. Any start vertex is accepted. CCW is required because the text says
  so twice ("must"), even though the description's example is actually clockwise.
- **eigenvectors_real**: The output must be a `(eigenvalues, eigenvectors)` pair, with eigenvector i in row i.
  - Eigenvalues are descending (1e-12 slack) and equal `eigvalsh(A)` within 1e-8·‖A‖₂.
  - Rows are orthonormal (max |VVᵀ−I| ≤ 1e-8).
  - Per-pair residual ‖Av−λv‖ ≤ 1e-8·‖A‖₂.
  - Any signs or basis of repeated eigenspaces is accepted.
- **gzip_compression**: Output must be bytes (or bytearray) and a valid gzip stream. Several members are allowed,
  and so is trailing NUL padding, as Python's gzip allows. It must decompress (bounded, so decompression bombs are
  safe; CRC and ISIZE are checked) to exactly the plaintext. Its length must be ≤ the length of
  `gzip.compress(plaintext, 9, mtime=0)`. zlib, raw-deflate and larger outputs are rejected.
- **kd_tree**: Each row must hold k distinct, valid indices.
  - The rows' true distances, sorted, must equal the true k smallest distances.
  - Rows must be in ascending order.
  - Ties may be broken arbitrarily.
  - The tolerance on squared distances is 1e-5·(|q|²+max|p|²), sized because the faiss reference is float32.
  - The true k-NN comes from faiss float32 candidates (k+16) refined exactly in float64, with a brute-force float64
    fallback when the margin is unclear.
  - `distances` may be squared L2 (what the reference actually returns) or plain Euclidean (what the text says), but
    one convention must be used consistently.
  - The `boundary_*` keys for the never-generated `hypercube_shell` distribution are ignored.
- **kernel_density_estimation**: Log-densities are recomputed exactly with sklearn's kernel shapes and normalisation.
  Per query, a value is accepted if any of these holds:
  - (a) it is within 1e-6 relative of the exact density, with the exact density bracketed by a 1e-9 distance
    perturbation so that compact-kernel boundaries are handled;
  - (b) it equals sklearn's own output within 1e-9. The reference tree code is accurate only to about 1e-15 of the
    kernel peak, so at very low densities it returns rounding residue, for example log p = −38 where p = 0;
  - (c) it is −inf where the true density is below 1e-300 (linear-space underflow).

  Cosine kernel: sklearn's normalising constant is wrong for even d and becomes negative or zero for most d ≥ 4, so
  the reference returns NaN or +inf there. Both sklearn's constant (where it is positive) and the exact constant
  S_{d−1}∫₀¹cos(πr/2)r^{d−1}dr are accepted. NaN and +inf are never accepted, so the reference's NaN outputs (and
  ref_A's, which delegates to sklearn) are rejected on those instances. One constant must be used for all queries.
- **kmeans**: k-means is NP-hard, and independent reference runs differ in cost by up to about 2× on small instances.
  A labelling is accepted if all of the following hold:
  - labels are in [0,k), with all k clusters non-empty (when n ≥ k);
  - it is a Lloyd fixed point: the labels are the assignment induced by their own centroids, which is the
    description's cost definition (one E-step may not lower the cost by more than 1e-6 relative). sklearn outputs
    satisfy this exactly, while mini-batch, seeding-only and few-iteration outputs do not;
  - the cost is ≤ 4× that of a fixed-seed sklearn run (a sanity bound only).
- **lasso**: Requires P(w) ≤ P* + 1e-6·|P*|, where P* is bracketed by duality. A submission whose own duality gap
  (residual-scaled dual point) is already ≤ 1e-6·P(w) is accepted without any solve. Otherwise the dual bound comes
  from an sklearn coordinate-descent solve with tol 1e-12, warm-started from the reference solve. The reference is
  typically 1e-8 from optimal. Fallback: accept if within 10× the reference solve's own suboptimality.
- **lu_factorization**: The convention is A = P·L·U, as stated. The transposed-P convention fails unless P is
  symmetric.
  - P must be an exact permutation matrix (0/1 within 1e-12).
  - L must be unit lower triangular and U upper triangular (structural zeros within 1e-12·scale).
  - ‖PLU−A‖_F ≤ 1e-8·‖A‖_F.
  - Any pivoting strategy is accepted.
- **matrix_sqrt**: Requires ‖X²−A‖_F ≤ 1e-8·max(‖A‖_F, min(‖X‖_F², 1e3‖A‖_F)), and the principal branch: every
  eigenvalue of X has Re ≥ −1e-7·max|λ|. Together these determine the principal root for generic A. Entries may be
  complex numbers or strings like `"1+2j"`.
- **max_flow_min_cost**: The flow must satisfy 0 ≤ F ≤ capacity (0 on non-edges) and conservation. Its value must
  equal the maximum flow, and its cost must equal the minimum cost over maximum flows (OR-tools; networkx for
  non-integer data). Tolerance is 1e-6·max capacity per quantity, and fractional flows are allowed.
  **The reference solve is buggy:** it stores costs under the edge attribute `cost`, but
  `networkx.max_flow_min_cost` reads `weight`, so the reference returns an arbitrary maximum flow. I follow the
  description (minimum total cost), so those reference outputs are rejected; ref_A's true min-cost flows pass.
- **minimum_spanning_tree**: Each edge must exist in the graph, in either orientation, with its weight within 1e-9.
  There must be no duplicates and no cycles, with n − (#components) edges, so a spanning forest is accepted if the
  graph is disconnected, as networkx returns. Total weight must be ≤ the MST weight + 1e-9 relative, and any MST is
  accepted when there are ties. List order is not checked: the text asks for (u,v) order "for consistency", but the
  description's own example is sorted by weight.
- **minimum_volume_ellipsoid**:
  - X must be symmetric (1e-8 relative) and positive definite.
  - Feasibility: max‖Xaᵢ+Y‖ ≤ 1+1e-6.
  - After rescaling to exact feasibility, −log det X ≤ f_opt + 1e-6·max(1,|f_opt|). f_opt comes from CLARABEL, as in
    the reference, with error about 1e-8.
  - The reported `objective_value` must equal −log det X within 1e-6 relative.
- **ode_lotkavolterra**: Compared with DOP853 at rtol = atol = 1e-12. The allowed relative error is
  max(1e-6, 2e-5·(T/1000)²), about 10× the reference's own error, which grows with the horizon. Fallback: accept if
  within 5× the reference integration's error on the instance. Both populations must be > 0.
- **ode_stiff_robertson**: Compared with the reference integration (Radau, rtol 1e-11, atol 1e-9, whose error is
  ≤ 1e-9). Per component, |Δ| ≤ 1e-6·|y| + 1e-11, and values must be non-negative.
- **pca**: V must be k×n with orthonormal rows (1e-8). The relative objective deficit must be ≤ 1e-6. The largest
  principal-angle sine to the top-k eigenspace of the centred covariance must be ≤ max(1e-6, 1e3·eps/relative gap).
  The objective alone is too insensitive: uncentred PCA loses only 1e-7–1e-10 of it. Any basis, sign or order of the
  optimal subspace is accepted.
- **polynomial_mixed**: Follows the description's rule: the roots must agree with the reference `np.roots` within
  1e-6 relative (plus a 1e-9 floor). The reference is computed with single-threaded BLAS like the reference, via
  `threadpoolctl`, which ships with scikit-learn and is imported optionally.
  - Matching is done as a multiset (optimal assignment), so near-ties in the order don't matter.
  - The list must be sorted by descending real part (1e-9 slack), with imaginary parts descending when real parts
    are exactly equal.
  - Note: for degree ≳ 30 these polynomials are so ill-conditioned that `np.roots` itself is far from the true
    roots, so effectively only `np.roots`-equivalent results pass. That is what the description prescribes.
- **procrustes**: G must be orthogonal (max |GᵀG−I| ≤ 1e-7) and ‖G−UVᵀ‖_F ≤ 1e-7·√n, where M = BAᵀ = USVᵀ and the
  optimum is unique for non-singular M. If M is numerically singular, the objective of the nearest orthogonal matrix
  must instead reach ‖M‖_* within 1e-10. The orthogonality tolerance is 1e-7 so that polar factors computed through
  eigh(MᵀM) still pass.
- **psd_cone_projection**: X must be symmetric, PSD, and ‖X−X*‖_F ≤ 1e-8·‖A‖_F, where X* is the unique projection
  computed by eigh.
- **qr_factorization**: Q must be n×n with orthonormal columns (1e-8), and R n×(n+1) upper triangular (1e-12·max|R|
  below the diagonal). ‖QR−A‖_F ≤ 1e-8·‖A‖_F. Any column signs are accepted.
- **randomized_svd**: U (n×k) and V (m×k, not Vᵀ) must have orthonormal columns (1e-8), with S ≥ 0. Sorted S must
  match the true top-k singular values within 1e-6 relative. The truth is a randomized SVD with extra oversampling,
  which is exact to machine precision on the generated low-rank + noise matrices. ‖A−USVᵀ‖_F must be ≤ (1+1e-6) ×
  the optimal rank-k error. S need not be sorted, but its columns must correspond to U and V. Fallback: accept if at
  least as accurate as the reference algorithm itself (for matrix types the generator never produces). Taken
  together, n_iter ≥ 1 passes and n_iter = 0 (30–400% excess error) fails.
- **shortest_path_dijkstra**: The full n×n matrix must equal scipy's undirected Dijkstra result within 1e-9
  (rel + abs). Unreachable pairs may be `None` or +inf (−inf and NaN are rejected), and the inf pattern must match
  exactly.
- **spectral_clustering**: Generated problems have no `true_labels`, and legitimate spectral variants can have an
  ARI as low as 0.25 with the reference. So labels are judged by the spectral objective: their k-means cost in the
  reference's spectral embedding. The normalised excess (c_sub−c_ref)/(c_one_cluster−c_ref) must be ≤ 0.5. sklearn
  variants score ≤ 0.03, discretize/cluster_qr/NJW ≤ 0.43, and random labels ≥ 0.89. Exactly k distinct integer
  labels are required (any ids). The optional `n_clusters` key must equal k.
- **tsp**: A closed tour of n+1 cities, with every city exactly once before returning. Any start city is accepted,
  since the text does not fix an origin. Its length (in the given direction; the matrix is asymmetric) must equal the
  optimum from CP-SAT AddCircuit, as in the reference, hinted with the submitted tour.
- **vertex_cover**: Distinct valid indices in any order. Every edge must be covered (`A[i][j]` or `A[j][i]` set; a
  self-loop forces its vertex). The size must equal the minimum cover size from CP-SAT, hinted with the submission.
  Any minimum cover is accepted.
