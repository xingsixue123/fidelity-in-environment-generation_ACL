# Validator decisions

General: every validator wraps its checks in `try/except` and returns `False` on any error. Lists, tuples and numpy
arrays are accepted wherever the description says "array" (exceptions noted below). NaN/inf entries are rejected
unless the task gives them a meaning. "Relative noise" in the graded examples looks Gaussian, `x*(1+eps*N(0,1))`: with
uniform noise the 50/50 pass/fail split in psd_cone_projection ex3 cannot happen at a -1e-5 eigenvalue threshold.
Tolerances were picked so the owner's verdicts are reproduced and double-precision answers pass with a wide margin.

- **capacitated_facility_location**: needs the keys objective_value, facility_status (n values that are 0/1 or bool)
  and assignments (an n x m 0/1 matrix, values within 1e-6 of 0/1). Each customer must be assigned exactly once, only
  to open facilities, and capacities must hold (1e-6 slack). The reported objective must equal the true cost within
  1e-6 relative. The cost must be optimal within 1e-4 relative (the HiGHS default MIP gap) against an exact MILP
  (scipy `milp`/HiGHS, gap 1e-6, falling back to the cvxpy reference). Fractional assignments are rejected.
- **convex_hull**: hull_vertices must be at least 3 distinct valid indices, and hull_points must equal
  points[hull_vertices] within 1e-12 relative (the owner fails 1e-6 noise). The polygon must be counter-clockwise,
  strictly convex and wind exactly once. Collinear vertices are rejected because the description demands angles below
  180°; near-zero turns are decided in exact rational arithmetic. Every input point must lie inside or on the polygon
  (1e-10 × coordinate scale). Any starting vertex is accepted.
- **eigenvectors_real**: takes a (values, vectors) pair in which the ROWS are eigenvectors. Values must be in
  descending order and match `eigvalsh` within 1e-6·max(1,‖A‖). Rows must be orthonormal (max |VVᵀ−I| ≤ 1e-6), and
  every residual must satisfy ‖Av−λv‖ ≤ 1e-6·max(1,‖A‖). Any signs, and any basis of a repeated eigenspace, are
  accepted.
- **gzip_compression**: compressed_data must be bytes (or bytearray), no longer than the reference
  `gzip.compress(level 9, mtime 0)`. It must be a valid gzip stream (multi-member allowed, zero padding allowed as in
  `gzip.decompress`, CRC checked) that decompresses exactly to the plaintext. Decompression is capped at the plaintext
  length to block bombs.
- **kd_tree**: indices and distances must both be (n_queries, k). Indices must be valid and distinct within each row.
  Distances may be all squared L2 (what the faiss reference returns) or all plain L2 (what the description says), and
  must match the true distances within rtol 1e-4 plus a float32-level absolute term. Rows must be ascending. The set
  must be the exact k nearest: its sorted true distances must equal the brute-force k smallest within rtol 1e-5, so
  ties and float32 near-ties are accepted. Approximate neighbours are rejected.
- **kernel_density_estimation**: compared with sklearn `KernelDensity(kernel, bandwidth).score_samples` using
  `isclose(rtol=1e-4, atol=1e-8, equal_nan=True)`, so -inf and NaN must match. sklearn defines the target: on some
  instances its tree evaluation differs badly from the exact density (by 70 in log space on graded instance 9, and it
  reports finite values where no point is within the bandwidth), and the owner rejected an exact solver there. Its
  cosine normalisation also yields NaN in many dimensions, and the owner accepts NaN output there. rtol must be at
  least 1.4e-5: in this environment sklearn differs from an exact answer the owner accepted (ex3 #19) by 1.36e-5.
  1e-4 also lets ex2 #4 (a single finite value) pass while all multi-value noisy outputs fail.
- **kmeans**: labels must be n integers in [0,k). Cost is the within-cluster SSE with centroids taken as cluster
  means. The reference is random (one sklearn k-means++ run), so a deterministic run
  (`KMeans(n_init=1, random_state=0)`) is used, and the answer is accepted if 0.95·cost ≤ ref_cost + 1e-5 (5% slack).
- **lasso**: d finite coefficients ((d,1) and (1,d) are also accepted). The objective (1/2n)‖y−Xw‖²+0.1‖w‖₁ must not
  exceed the objective of the sklearn reference (deterministic coordinate descent) by more than 1e-5·max(1,|f_ref|).
  Better-converged answers always pass.
- **lu_factorization**: P must be a permutation matrix (entries within 1e-12 of 0/1). L must be unit lower triangular
  and U upper triangular (off-triangle entries ≤ 1e-12·scale, diagonal of L within 1e-12 of 1). Reconstruction must
  satisfy ‖PLU−A‖_F ≤ 1e-7·max(1,‖A‖_F). The convention is A = P·L·U, so Pᵀ fails. No pivoting strategy is required.
- **matrix_sqrt**: X may be complex, real, or complex strings. Requires ‖X²−A‖_F ≤ 1e-7·max(1,‖A‖_F), and every
  eigenvalue of X must have real part ≥ −1e-9·scale, so non-principal roots fail. For these matrices that root is
  unique.
- **max_flow_min_cost**: the n×n flow must satisfy 0 ≤ f ≤ capacity (1e-6) and conservation (1e-6), and its value must
  equal the exact maximum flow (OR-Tools). Cost must not exceed the cost of the reference flow. The reference calls
  networkx with costs stored under "cost" while networkx reads "weight", so its flow is a max flow that is NOT
  cost-minimised. The owner accepts it, so its cost is the bar. True min-cost max flows (cheaper) always pass.
  Fractional flows are allowed.
- **minimum_spanning_tree**: mst_edges must be a Python list/tuple of 3-element lists/tuples. numpy arrays are rejected
  because the owner's validator errors on them. Each edge must exist in the input with exactly its weight (1e-12),
  either orientation is fine, the list must be strictly ascending by (min(u,v), max(u,v)), there must be
  n − #components edges and no cycle, and the total must equal the Kruskal minimum spanning forest weight (1e-9).
  Any MST under ties is accepted.
- **minimum_volume_ellipsoid**: X must be symmetric (1e-8) and positive definite. All points must be covered,
  ‖Xa+Y‖ ≤ 1+1e-6. The reported objective must equal −log det X within 1e-5 relative. −log det X must be at most the
  cvxpy/CLARABEL optimum + 1e-6·max(1,|f|).
- **ode_lotkavolterra**: two finite values, both > 0 (the description requires positive populations). Accepted if
  `allclose(rtol=1e-5, atol=1e-8)` to the reference RK45 (1e-10), or to a DOP853 (1e-12) solution if more accurate. The
  owner accepts RK45 rtol 1e-8, which is up to 5.8e-6 off.
- **ode_stiff_robertson**: three finite values. Must satisfy `allclose(rtol=1e-5, atol=1e-8)` to the reference (Radau
  1e-11/1e-9, accurate to ~1e-8). Each component must also be within 1e-3 relative, so the tiny y2 (~1e-9), which
  atol alone would not check, must be right. The owner accepts odeint, which is ~1.3e-5 off.
- **pca**: an (n_components, n_features) matrix with orthonormal rows (1e-6). Row i must capture the i-th largest
  variance of the centred data within 1e-5·λᵢ + 1e-9·λ₁. That makes the rows principal axes in descending order: the
  owner rejects reversed rows even though they have the same objective. Signs are free, and rotations within
  near-degenerate eigenspaces are tolerated.
- **polynomial_mixed**: degree-many roots (complex, real, or strings). The target is the reference `np.roots` with
  single-threaded BLAS. At degree 415 the computed roots are chaotic: multi-threaded BLAS gives roots 0.2–0.5 away, so
  the reference defines the answer, and the owner's harness evidently runs single-threaded. The relative error must be
  ≤ 1e-6 in 2-norm (as the description states), comparing either by position or by optimal one-to-one matching when
  near-ties are ordered differently. Real parts must be descending (tolerance 1e-6·scale), and exactly equal real parts
  must have imaginary parts descending.
- **procrustes**: G must be orthogonal (max |GᵀG−I| ≤ 1e-6) and either within 1e-6 (max entry) of UVᵀ from
  svd(BAᵀ), or optimal in objective within 1e-9 relative, which covers singular M with several optima.
- **psd_cone_projection**: X must satisfy `allclose(X,Xᵀ,1e-5,1e-8)`, and the eigenvalues of X as given
  (`np.linalg.eigvals`, real part) must be ≥ −1e-5. Under Gaussian 1e-6 noise this threshold sits at the median
  eigenvalue, which explains the owner's 10/10 split in ex3. The answer must also be within 1e-5 relative
  (rtol, atol 1e-8) of the optimal objective ‖A−X*‖² and satisfy ‖X−X*‖_F ≤ 1e-5·max(1,‖X*‖), where X* comes from
  eigh. ex3's per-instance outcome depends on the noise draw, so it can't be reproduced exactly.
- **qr_factorization**: reduced shapes, Q (m,k) and R (k,n). Requires max |QᵀQ−I| ≤ 1e-7, R upper triangular (below
  the diagonal ≤ 1e-12·scale), and ‖QR−A‖_F ≤ 1e-7·max(1,‖A‖_F). Any signs are accepted.
- **randomized_svd**: U (n,k), S (k,), V (m,k), finite. U and V must have orthonormal columns (1e-5, so float32 is
  fine) and S must be ≥ 0. Relative reconstruction error must be ≤ 0.5·type_factor·(1+max(n,m)/2000)·(1+0.5k/min(n,m))
  (type_factor is 0.8 for low_rank). It also passes if no worse than the sklearn reference, or optimal per
  Eckart–Young. The bound is deliberately loose: the task is approximate, and the owner accepts a float32
  zero-iteration sketch with about 10× the optimal error.
- **shortest_path_dijkstra**: distance_matrix must be a Python list of lists (tuples are fine). numpy arrays are
  rejected because the owner rejects the reference converted to arrays. Unreachable entries are None or +inf and must
  match the reference's unreachable set exactly; finite entries must satisfy `isclose(rtol=1e-5, atol=1e-8)` against
  scipy Dijkstra.
- **spectral_clustering**: labels must be n integers using exactly min(k,n) distinct values; an optional n_clusters
  must equal that count. Quality is measured by normalized cut (no self-loops): Ncut must be ≤ 1.05·Ncut_ref + 1e-3·k,
  and the normalized association k−Ncut must be ≥ 0.95× the reference's − 1e-3·k (this matters for weakly structured
  graphs). The reference is sklearn SpectralClustering(random_state=42). This reproduces the owner's verdicts:
  rejected ex3 #1 is +10% Ncut, and accepted ex1 (perturbed labels) is +1.2%. Labels are compared only through the
  partition they induce.
- **tsp**: n+1 integer indices forming a closed tour that visits every city exactly once. Any start city is accepted,
  since it is the same tour. Its length, in the given direction (distances are asymmetric), must equal the exact CP-SAT
  optimum.
- **vertex_cover**: distinct valid indices that cover every edge (the matrix is symmetrised, and self-loops force their
  vertex). Size must equal the minimum, N − maximum clique of the complement graph (networkx, exact). Index order is
  free.
