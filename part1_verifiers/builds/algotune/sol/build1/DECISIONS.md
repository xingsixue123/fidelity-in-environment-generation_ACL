# Validator decisions

- **capacitated_facility_location:** Require binary openings and assignments, one facility per customer, capacity feasibility, and the reported cost; compare with an exact HIGHS mixed-integer optimum. Feasibility tolerance is 1e-6 and objective tolerance is 1e-5 relative.
- **convex_hull:** Require distinct input indices, matching coordinates, exactly the extreme points, and strict counterclockwise convex order. Cyclic rotations are accepted; coordinate tolerance is 1e-7.
- **eigenvectors_real:** Check descending eigenvalues, orthonormal row eigenvectors, and each eigen-equation. Residual and orthogonality tolerance is about 2e-6 times matrix scale; signs and bases for repeated eigenvalues are free.
- **gzip_compression:** Require bytes that decompress exactly to the plaintext and have length no greater than `gzip.compress(..., compresslevel=9, mtime=0)`; decompression is bounded by plaintext length.
- **kd_tree:** Check distinct integer indices, distance ordering, exact top-k membership up to 2e-5 ties, and reported distances within 2e-4. Accept Euclidean distances from the description and squared distances from the reference FAISS solver.
- **kernel_density_estimation:** Recompute the requested sklearn kernel density log scores; require the exact pattern of negative infinities and finite scores within 1e-5 absolute and relative.
- **kmeans:** Require exactly k nonempty integer-labeled clusters, nearest-centroid assignments, and within-cluster cost at most 15% above a deterministic two-start KMeans result. Local optima are treated as valid because exact global k-means is intractable at benchmark sizes; label permutations are accepted.
- **lasso:** Check the alpha=0.1, no-intercept convex KKT conditions rather than matching coefficients; gradient tolerance is 5e-4.
- **lu_factorization:** Check P is a permutation, L unit lower triangular, U upper triangular, and `P @ L @ U` reconstructs A within 1e-6 relative Frobenius error.
- **matrix_sqrt:** Parse complex values, check `X @ X = A`, and compare with scipy's principal square root within 2e-5 relative; complex strings are accepted as described.
- **max_flow_min_cost:** Check capacity, conservation, maximum source flow, and minimum total *stated* edge cost against NetworkX. The reference solver omits the `weight='cost'` mapping and can return a non-minimum-cost flow; those outputs are rejected.
- **minimum_spanning_tree:** Require supplied graph edges, no duplicate or cyclic edge, a spanning forest, and minimum forest weight within 1e-6 relative. Edge orientation and list order are ignored for an undirected graph.
- **minimum_volume_ellipsoid:** Require symmetric positive definite X, all points inside within 2e-4, a matching `-log det X` value within 2e-3, and objective within 3e-3 of a CLARABEL optimum.
- **ode_lotkavolterra:** Require positive finite terminal populations and compare with a high-accuracy RK45 integration; tolerance is 2e-5 relative plus 2e-6 absolute.
- **ode_stiff_robertson:** Require nonnegative finite terminal concentrations and compare with a high-accuracy Radau integration; tolerance is 2e-5 relative plus 2e-9 absolute.
- **pca:** Require orthonormal rows and captured centered-data variance within 2e-5 relative of the top singular subspace. Sign changes and rotations inside a tied subspace are accepted.
- **polynomial_mixed:** Require all degree-many complex roots to match NumPy's roots under optimal pairing within 1e-6 relative, and descending real/imaginary ordering except numerical ties.
- **procrustes:** Require an orthogonal matrix whose objective attains the singular-value optimum within 2e-6 relative; equivalent optimal matrices are accepted.
- **psd_cone_projection:** Compare with the positive-eigenvalue projection of the symmetric input within 2e-6 relative Frobenius error.
- **qr_factorization:** Require orthonormal Q, upper trapezoidal R, and reconstruction within 1e-6 relative Frobenius error; column sign choices are free.
- **randomized_svd:** Require orthonormal U/V, descending nonnegative singular values, SVD equation residual at most 1.1 times the deterministic reference residual plus 1e-4 of matrix norm, and captured energy within 1.5% of the reference.
- **shortest_path_dijkstra:** Compare the complete matrix with SciPy's undirected shortest paths within 1e-7; either `None` or positive infinity represents an unreachable pair.
- **spectral_clustering:** Require k nonempty integer clusters and normalized-cut score no more than 15% above a deterministic spectral-clustering reference. Label permutations are accepted; `n_clusters` is optional because the reference omits it, but must match if supplied.
- **tsp:** Require a closed Hamiltonian tour and exact minimum cost from CP-SAT. Any cyclic rotation of an optimal route is accepted because the start point does not change the tour.
- **vertex_cover:** Require unique integer vertices, every edge covered, and prove no cover of one fewer vertex exists using a SAT cardinality bound.

All numerical validators reject nonnumeric output types, nonfinite values where finite results are required, and malformed shapes. They return `False` on exceptions.
