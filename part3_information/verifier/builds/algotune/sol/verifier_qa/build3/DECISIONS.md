# Validator decisions

- capacitated_facility_location: Round assignments to nearest 0/1, cast status to bool, check service/capacity/opening; recompute cost and require at most 1.01 times HiGHS optimum plus 1e-6. Reported objective is ignored but required.
- convex_hull: Require distinct, nondegenerate CCW indexed vertices and matching hull points (1e-6 absolute, 1e-5 relative); zero turns are allowed and all points must be inside each edge within 1e-9 cross product.
- eigenvectors_real: Require row vectors, sorted eigenvalues, unit orthonormal rows within 1e-6, and normalized residual at most 1e-6.
- gzip_compression: Require bytes gzip data decompressing exactly, at most ceil(1.001 times deterministic level 9 size).
- kd_tree: Require distinct integer indices per query and ascending exact squared top-k distances within 1e-4 absolute and relative.
- kernel_density_estimation: Compare sklearn log densities, matching finite positions and finite values within 1e-6 absolute plus 1e-4 relative.
- kmeans: Integer labels in [0,k); within-cluster cost must satisfy 0.95 cost <= fresh unseeded sklearn KMeans cost + 1e-5. Empty clusters allowed.
- lasso: Require finite coefficient vector and objective no greater than fresh sklearn Lasso objective + 1e-5.
- lu_factorization: Require permutation within 1e-8, triangular zeros within 1e-8, and PLU close to A at 1e-6; L diagonal unrestricted.
- matrix_sqrt: Require nested-list X with square close to A at rtol 1e-5, atol 1e-8; empty X only if scipy sqrtm fails.
- max_flow_min_cost: Check capacities, nonnegative real flows, conservation and zero loops within 1e-5; compare total flow and cost with the benchmark NetworkX reference flow at 1e-5.
- minimum_spanning_tree: Require exact NetworkX reference edge list, sorted by endpoints with canonical orientation and matching weights.
- minimum_volume_ellipsoid: Require symmetric nearly PSD X, point constraints within 1e-8, reported -logdet within 1e-5 relative, and CLARABEL objective within 1%.
- ode_lotkavolterra: Compare each finite nonnegative component with RK45 at rtol 1e-5, atol 1e-8.
- ode_stiff_robertson: Compare each component against Radau and BDF with adaptive rtol 3e-6/1e-5 and atol 3e-9/1e-8; enforce mass and nonnegativity.
- pca: Require orthonormal component rows and alignment with centered-data SVD components, allowing sign, within 1e-4 relative and 1e-5 absolute.
- polynomial_mixed: Compare sorted roots positionally to single-threaded np.roots with norm-relative error at most 1e-6.
- procrustes: Compare G with SVD optimum within rtol/atol 1e-5 and check orthogonality.
- psd_cone_projection: Require symmetric PSD matrix with eigenvalues >= -1e-5 and projection objective within 1e-5 relative of eigenvalue-clipping optimum.
- qr_factorization: Require orthonormal Q, QR=A within 1e-6 absolute, and leading R lower entries <=1e-6.
- randomized_svd: Require orthonormal U,V, nonnegative descending S, and capped matrix-type-dependent reconstruction error per owner formula.
- shortest_path_dijkstra: Compare CSR undirected Dijkstra distances at rtol 1e-5/atol 1e-8, using None or positive infinity for unreachable nodes.
- spectral_clustering: Use deterministic normalized-similarity spectral reference and require agreement or Ncut quality, plus structural signals and floors; weak graphs relax thresholds.
- tsp: Require integer tour starting/ending at 0 with every city once and positive arcs; cost must equal proven CP-SAT optimum.
- vertex_cover: Require cover with list length equal to minimum cover size, certified by PySAT; repeated vertices count toward length.

All validators reject unsupported lazy or ndarray-subclass outputs and return False on malformed data or reference failure unless a stated task-specific fallback applies.
