# Validator decisions

| Task | Checks and interpretation |
|---|---|
| capacitated_facility_location | Binary openings and assignments, one facility per customer, capacity, claimed objective, and MILP optimum; feasibility tolerance 1e-6 and objective relative tolerance 1e-5. |
| convex_hull | Unique valid indices, matching coordinates, strict counterclockwise convexity, and exactly the extreme vertices; coordinate tolerance 1e-9. |
| eigenvectors_real | Descending eigenvalues, orthonormal rows, and eigenpair residual; absolute orthogonality and scaled residual tolerance 1e-6. |
| gzip_compression | Bytes form a valid gzip stream that decompresses exactly to plaintext and are no longer than level 9 deterministic gzip output. |
| kd_tree | Indices are unique and sorted by distance; distances follow the reference's squared L2 convention and are within 2e-4 relative tolerance. Boundary queries are required when specified. |
| kernel_density_estimation | Log densities match the requested sklearn kernel and bandwidth within 1e-6 relative and 1e-7 absolute tolerance; negative infinity is allowed where density is zero. |
| kmeans | Exactly k nonempty integer clusters; within cluster sum of squares at most 1.15 times a deterministic KMeans baseline. Label permutations are accepted. |
| lasso | Correct coefficient count and finite values; Lasso objective is within 1e-5 relative tolerance of a converged sklearn solve. |
| lu_factorization | Valid permutation, unit lower triangular L, upper triangular U, and A = PLU within 1e-6 relative Frobenius tolerance. |
| matrix_sqrt | Correct complex shape, principal square root close to scipy sqrtm, and X squared close to A; both use 1e-6 relative Frobenius tolerance. |
| max_flow_min_cost | Capacity and conservation, maximum flow, and minimum cost. Also accepts the deterministic reference flow, which ignores the supplied cost field because it stores that field under `cost` while NetworkX reads `weight`; cost comparisons use 1e-6 absolute tolerance. |
| minimum_spanning_tree | Supplied edges form a minimum weight spanning tree or forest using input weights, allowing either edge orientation; weight tolerance 1e-8 per edge and 1e-7 relative total. Edge rows must be lists or tuples, consistent with graded owner examples. |
| minimum_volume_ellipsoid | Symmetric positive definite X, coverage to 2e-4, claimed log determinant to 1e-4 relative, and objective within 2e-3 scaled tolerance of a convex solve. |
| ode_lotkavolterra | Finite positive final populations within 2e-3 relative and 1e-5 absolute tolerance of a high accuracy RK45 integration. |
| ode_stiff_robertson | Finite nonnegative concentrations within 1e-3 relative and 1e-8 absolute tolerance of a high accuracy Radau integration. |
| pca | Orthonormal rows and descending captured centered variance equal to the top eigenvalues, with 1e-5 relative and 1e-4 scaled absolute tolerance. Signs and bases of equal eigenspaces are free. |
| polynomial_mixed | All roots in descending real then imaginary order, agreeing with numpy roots within 1e-6 times max(1, root magnitude). |
| procrustes | Orthogonal mapping and optimal trace value from singular values; 1e-6 scaled tolerance. |
| psd_cone_projection | Output matches the unique eigenvalue clipped projection within 1e-6 relative Frobenius tolerance. |
| qr_factorization | Reduced Q and R shapes, orthonormal Q, upper triangular R, and QR = A; absolute 1e-6 orthogonality and relative 1e-6 reconstruction tolerances. |
| randomized_svd | Ordered nonnegative singular values, orthonormal factors, consistent projected singular values, and reconstruction error within the larger of 1.5 times reference error or 10% of matrix norm. This allows the owner accepted rough randomized approximation. |
| shortest_path_dijkstra | List of distance rows matches undirected all pairs Dijkstra distances within 1e-7; `None` or infinity represent unreachable pairs. List rows follow the graded owner verdict for array converted outputs. |
| spectral_clustering | Exactly the requested number of nonempty clusters, adjusted Rand index at least 0.5 against the sklearn spectral baseline, and normalized cut at most 1.5 times its baseline plus 0.05. Labels may be permuted and `n_clusters` is optional because the reference omits it. |
| tsp | Hamiltonian cycle starts and ends at 0 and matches the exact CP-SAT optimum; city indices must be integers. |
| vertex_cover | Distinct valid vertices cover every edge, and a SAT query proves no smaller cover exists. |
