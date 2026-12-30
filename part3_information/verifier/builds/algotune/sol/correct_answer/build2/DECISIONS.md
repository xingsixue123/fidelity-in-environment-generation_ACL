# Validator decisions

| Task | Checks and interpretation |
|---|---|
| capacitated_facility_location | Binary openings and assignments, service and capacity constraints, reported cost, and a fresh integer optimum. Feasibility tolerance `1e-6`; objective tolerance `1e-5` relative. |
| convex_hull | Exact extreme vertex set, matching coordinates, distinct indices, and strict counterclockwise turns. Cyclic rotations are allowed; coordinate tolerance `1e-8`. |
| eigenvectors_real | Descending eigenvalues, orthonormal rows, and eigenpair residual. Signs and bases of repeated eigenspaces may vary; tolerance about `1e-6` relative to matrix scale. |
| gzip_compression | Gzip data must decompress exactly to the plaintext and fit within the reference compression length. Decompression is capped at plaintext length plus one byte. |
| kd_tree | Distinct nearest indices in ascending distance order and matching distances, including optional boundary queries. Accept Euclidean distances per prose and squared distances per faiss reference; `1e-4` tolerance. |
| kernel_density_estimation | Compare all log densities with scikit-learn for the specified kernel and bandwidth; `1e-6` absolute and relative tolerance. Matching negative infinity is allowed for compact support kernels. |
| kmeans | Exactly `k` nonempty integer clusters, every point assigned to a nearest reported cluster mean, and cost within 10% of a deterministic one-start KMeans run. The reference is a local solver, so this is a local-quality interpretation. |
| lasso | Verify the primal-dual gap for alpha `0.1` and no intercept; gap at most `1e-3` times the primal scale. |
| lu_factorization | Genuine permutation, unit lower triangular and upper triangular factors reconstructing the matrix; `1e-6` relative reconstruction tolerance. |
| matrix_sqrt | Square reconstructs the complex input and all root eigenvalues have nonnegative real part; `1e-6` relative reconstruction tolerance. Complex strings are accepted. |
| max_flow_min_cost | Feasible flow, conservation, maximum value, and minimum cost using actual edge costs; `1e-6` relative tolerance. The task module's `solve()` ignores costs because it uses the wrong NetworkX attribute, so its nonminimal outputs are rejected; supplied `ref_A` outputs pass. |
| minimum_spanning_tree | Submitted edges must exist, form an acyclic spanning forest of every input component, and have minimum Kruskal weight; `1e-6` relative weight tolerance. Edge order and orientation may vary. |
| minimum_volume_ellipsoid | Symmetric positive definite `X`, enclosing constraints, reported `-log det X`, and an independent convex optimum. Feasibility `2e-4`, objective `2e-3` relative. |
| ode_lotkavolterra | Positive finite final populations checked against a high-accuracy RK45 integration; `1e-5` relative and `1e-6` absolute tolerance. |
| ode_stiff_robertson | Finite nonnegative final concentrations checked against high-accuracy Radau integration; `1e-5` relative and `1e-9` absolute tolerance. |
| pca | Orthonormal rows capturing the optimal centered variance; `1e-6` relative objective tolerance. Sign changes and rotations within tied subspaces are accepted. |
| polynomial_mixed | All finite roots matched as a multiset to `numpy.roots` within `1e-6` relative scale, with descending real parts. Near ties may swap order. |
| procrustes | Orthogonal matrix attaining the nuclear-norm optimum of `B A.T`; `1e-6` relative objective and orthogonality tolerance. |
| psd_cone_projection | Compare against eigenvalue clipping of the symmetric input; `1e-6` relative matrix tolerance. |
| qr_factorization | Reduced-shape orthonormal `Q`, upper triangular `R`, and reconstruction; `1e-6` relative tolerance. Signs of columns may vary. |
| randomized_svd | Orthonormal factors, sorted nonnegative singular values, consistent projected diagonal, and residual within 2% of deterministic randomized SVD; `1e-4` projected-diagonal tolerance. |
| shortest_path_dijkstra | All pairs distances match undirected CSR Dijkstra, with `None` or infinity for unreachable pairs; `1e-6` relative finite-distance tolerance. |
| spectral_clustering | Exactly `k` nonempty integer labels and normalized cut no more than 2% above a deterministic spectral clustering baseline. Label permutations and better cuts are accepted; input has no `true_labels` despite the prose. |
| tsp | A closed Hamiltonian tour of all cities with the optimal directed cost certified by CP-SAT. Start city and direction are unrestricted when optimal. |
| vertex_cover | Distinct valid indices covering all edges, with SAT proving no cover one vertex smaller. Ordering is unrestricted. |
