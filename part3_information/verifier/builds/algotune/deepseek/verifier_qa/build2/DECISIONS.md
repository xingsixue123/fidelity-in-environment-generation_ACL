# Validator decisions

General: validators return `False` rather than raising.  Numeric solution leaves must be plain
real numeric types or numpy numeric arrays; generators, object arrays and numeric strings are
rejected, except that `matrix_sqrt` and `polynomial_mixed` accept numpy-parseable complex
strings.  Problems are not mutated.  Reference-based checks recompute the reference at call
time; a failed reference rejects except where the task-specific notes below say otherwise.

- **capacitated_facility_location**: assignments are rounded to nearest 0/1 and clipped (as the
  reference does); `facility_status` is cast to bool from finite numeric values.  Checks customer
  coverage, capacity, and x<=y, then recomputes cost and accepts iff it is <= 1.01 * HiGHS MIP
  optimum + 1e-6.  `objective_value` is required but ignored numerically.
- **convex_hull**: vertices must be distinct integral indices (integral floats accepted), at
  least three; hull_points must equal points[vertices] within rtol 1e-5/atol 1e-6.  Requires
  positive CCW area, no strictly negative consecutive turn (collinear is allowed), and every
  point on/left of every edge with slack 1e-9.
- **eigenvectors_real**: rows-only layout.  Eigenvalues real and descending (1e-8 scale slack);
  eigenvectors orthonormal within 1e-6; residual ||Av-lambda v|| <= 1e-6*||A||_F per vector.
- **gzip_compression**: compressed_data must be bytes (bytes subclasses converted; bytearray and
  memoryview rejected).  gzip.decompress must reproduce plaintext exactly and the stream must be
  no longer than ceil(1.001 * len(gzip level 9, mtime 0)).
- **kd_tree**: indices must be genuine integers (integral floats rejected), in range, distinct
  per row.  Distances are squared Euclidean: each must match its own point and the exact
  brute-force top-k within rtol=atol=1e-4; non-negative and non-decreasing (decrease <= 1e-5).
- **kernel_density_estimation**: sklearn KernelDensity reference.  Non-finite positions must
  match exactly; finite entries satisfy |diff| <= 1e-6 + 1e-4*|ref|.  Reference failure rejects.
- **kmeans**: labels must be genuine integers in [0,k); empty clusters allowed.  Cost is the
  within-cluster sum of squared distances to cluster means; accept iff 0.95*cost <= fresh,
  unseeded sklearn KMeans reference cost + 1e-5.  Reference failure falls back to all-zero labels.
- **lasso**: coefficients only enter through the objective (1/(2m))||y-Xw||^2 + 0.1||w||_1.
  Accept iff it is <= the fresh sklearn Lasso(alpha=0.1, fit_intercept=False) objective + 1e-5.
  Reference failure falls back to zero coefficients.
- **lu_factorization**: P entries within 1e-8 of 0/1 and P a permutation matrix; L above-diagonal
  and U below-diagonal entries within 1e-8 of zero (diagonals free); |P L U - A| <= 1e-6 +
  1e-6|A| elementwise.
- **matrix_sqrt**: X must be a nested list (numeric strings parsed as complex).  For non-empty X
  the whole test is |X X - A| <= 1e-8 + 1e-5|A| elementwise (no separate principal-branch test).
  Empty X is accepted only when scipy.linalg.sqrtm also fails.
- **max_flow_min_cost**: real flows accepted with absolute tolerance 1e-5 for non-negativity,
  capacity (including reverse directions and self loops), conservation at intermediate nodes,
  and source/sink balance.  Total flow must be >= reference max flow - 1e-5 and cost <= reference
  min cost + 1e-5; reference failure rejects.
- **minimum_spanning_tree**: must equal the networkx reference exactly: same edges and weights,
  u<v, sorted by (u,v), including the reference's tie choice.  Integral-float endpoints compare
  by value; weights compare exactly.
- **minimum_volume_ellipsoid**: X symmetric (rtol 1e-5/atol 1e-8) with eigenvalues >= -1e-8;
  every ||X a_i + Y|| <= 1+1e-8; reported objective must equal -log det X within rtol 1e-5/atol
  1e-8 and be within 1% of the CLARABEL reference in either direction.
- **ode_lotkavolterra**: final state compared elementwise to solve_ivp RK45 with rtol=atol=1e-10:
  |diff| <= 1e-8 + 1e-5|ref|.  Must match y0's shape, be finite and non-negative (allowing
  -1e-9 numerical slack).  Reference failure rejects.
- **ode_stiff_robertson**: compares against Radau (1e-11/1e-9) and BDF (5e-10/1e-9).  Uses
  rtol=3e-6, atol=3e-9 when the two references agree within 5e-6/5e-9, else rtol=1e-5,
  atol=1e-8.  All components >= -1e-10 and sum(y) within 5e-6 of sum(y0).
- **pca**: V must have shape (n_components, n_features) with orthonormal rows (allclose rtol
  1e-4/atol 1e-5).  Its centered projected energy must be within atol 1e-5 + rtol 1e-4 of the
  sum of the top-r squared singular values; this accepts any optimal orthonormal basis (signs and
  rotations within degenerate eigenspaces).
- **polynomial_mixed**: compare position-by-position with single-threaded np.roots output sorted
  descending by (real, imag).  Same length, finite, normwise relative error <= 1e-6 with the
  specified +1e-12 denominator floor.  Complex strings are accepted.
- **procrustes**: G must be within atol 1e-5 plus rtol 1e-5 of the SVD reference U V^T and be
  orthogonal within the same tolerance.  Reference failure rejects.
- **psd_cone_projection**: X must be symmetric, eigenvalues >= -1e-5; the Frobenius objective
  ||A-X||_F^2 must be <= the optimal value (sum of squared negative eigenvalues of A) times
  1+1e-5, plus 1e-8 absolute slack.
- **qr_factorization**: Q has shape (m,min(m,n)), R shape (min(m,n),n); |Q^T Q-I| <= 1e-6,
  |Q R-A| <= 1e-6 elementwise, and entries below the diagonal of R's leading block <= 1e-6.
  Column sign choices are therefore accepted.
- **randomized_svd**: U (n x k) and V (m x k) have orthonormal columns within atol 1e-5; S has
  length k, is finite, non-negative and non-increasing.  No singular values are compared; only
  ||A-U diag(S) V^T||_F / max(1,||A||_F) <= the owner-specified type/size/k tolerance capped at
  0.9 is enforced.
- **shortest_path_dijkstra**: scipy shortest_path reference.  Reachable entries must be finite
  and within rtol 1e-5/atol 1e-8; unreachable entries must be None or +inf.  An empty
  distance_matrix is accepted only if reference construction/solving fails.
- **spectral_clustering**: builds its own deterministic reference from the zero-diagonal clipped
  similarity: smallest-k eigenvectors of I-D^-1/2 S D^-1/2, rows normalized, farthest-first
  initialization (first point index 0), 15 Lloyd iterations.  Requires the specified label count
  and applies the owner's ARI/NMI/Ncut, structural-signal and floor rules, with the weak-graph
  thresholds.  Argmax-over-k-column-window labelings are rejected outright; a few other obvious
  shortcut patterns require exact reference agreement, the floors and two structural signals.
  Top-10% pairs use floor(0.1*pairs) (at least one); Ncut and modularity use the zero-diagonal S.
- **tsp**: tour must have exactly n+1 genuine integer entries, start and end at 0, contain every
  other city exactly once, and traverse only positive distances.  Cost must not exceed the CP-SAT
  optimum + 1e-6; reference failure rejects.
- **vertex_cover**: node ids may be integral floats (cast to int); repeats are not de-duplicated.
  The list length must equal the reference minimum-cover size and every edge must have an
  endpoint in the selected set.  Reference failure falls back to the all-vertices cover.
