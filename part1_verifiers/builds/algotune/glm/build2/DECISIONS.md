# Validator decisions

All validators return `False` for malformed, non-finite, dimensionally wrong, infeasible, incomplete, or invalid answers. They generally accept NumPy arrays, lists, and tuples where the task format permits a sequence/matrix. Floating-point comparisons use relative tolerances scaled by the relevant objective or matrix norm; task-specific choices are below. Optimization checks compare the submitted objective/quality to an independently solved reference, rather than requiring the reference's particular feasible point.

When a task explicitly specifies ordering (for example, eigenvalues or neighbor distances), validators require that ordering up to numerical tolerance and reject exact duplicate reported values.

- `capacitated_facility_location.py`: Re-rounds near-integral facility/assignment variables, checks integrality, capacity, assignment, and open-facility constraints, then recomputes the objective and requires it to match an independently solved CVXPY/HIGHS optimum within `1e-5` relative tolerance.
- `convex_hull.py`: Requires integer hull indices, matching coordinates, exactly the same index set as SciPy's hull, and a positively oriented (counter-clockwise) polygon.
- `eigenvectors_real.py`: Requires real, descending eigenvalues and row eigenvectors; checks row orthonormality and reconstructs `A` with relative spectral residual at most `5e-6`.
- `gzip_compression.py`: Requires a bytes payload that decompresses exactly to the plaintext and is no longer than deterministic gzip level-9 output; the reference's particular compression implementation is not otherwise required.
- `kd_tree.py`: Uses exact float32 squared Euclidean distances. It allows ties to be reported in any valid index order, but requires ascending reported distances and each row to contain the `min(k, n_points)` true nearest-distance values within `1e-3` relative tolerance.
- `kernel_density_estimation.py`: Reconstructs scikit-learn's KDE with the specified kernel/bandwidth and compares log densities within `1e-5` relative tolerance.
- `kmeans.py`: Recomputes the objective from submitted labels, rejects empty clusters, and requires a cost no worse than a deterministic multi-start scikit-learn KMeans reference within `1e-6` relative tolerance; cluster-label permutation is allowed.
- `lasso.py`: Evaluates the stated unintercepted Lasso objective and requires it to match a scikit-learn reference optimum within `1e-5` relative tolerance, rather than requiring a particular coefficient vector.
- `lu_factorization.py`: Checks that `P` is a nonnegative permutation, `L` is unit lower triangular, `U` is upper triangular, and `P L U` reconstructs `A` within `1e-6` relative max-element tolerance.
- `matrix_sqrt.py`: Requires finite complex output with the correct shape, compares it to SciPy's principal `sqrtm` result, and checks `X @ X = A` within `1e-5` relative spectral tolerance.
- `max_flow_min_cost.py`: Checks capacities, conservation, and maximum-flow value. The bundled reference calls NetworkX without setting `weight`, so its edge costs are ignored; to avoid rejecting the reference, any feasible maximum flow is accepted rather than enforcing the second-stage minimum cost.
- `minimum_spanning_tree.py`: Requires a spanning tree using only original edges and weights, in ascending `(u, v)` order with orientation-insensitive edge normalization, and checks total weight against a Kruskal optimum within `1e-6` relative tolerance.
- `minimum_volume_ellipsoid.py`: Requires symmetric positive definite `X`, finite `Y`, all covering constraints, recomputes `-logdet(X)`, and compares it to a CLARABEL reference optimum within `5e-4` relative tolerance.
- `ode_lotkavolterra.py`: Requires a finite positive final pair and re-integrates with high-accuracy RK45 (`rtol=atol=1e-10`); comparison tolerance is `1e-5` relative.
- `ode_stiff_robertson.py`: Requires nonnegative finite values and re-integrates with high-accuracy Radau (`rtol=1e-11`, `atol=1e-9`); comparison tolerance is `1e-4` relative to accommodate legitimate stiff-solver roundoff.
- `pca.py`: Requires orthonormal component rows and checks that the centered-data projection attains the top singular-subspace energy within `1e-5` relative tolerance, allowing arbitrary orthogonal basis/sign choices.
- `polynomial_mixed.py`: Converts all returned roots to complex, checks the root count, and matches roots to NumPy roots by a minimum-distance assignment within `1e-6` relative tolerance; near-tie ordering is not treated as semantic.
- `procrustes.py`: Requires an orthogonal matrix and compares its Frobenius objective with the SVD-derived optimum within `1e-6` relative tolerance.
- `psd_cone_projection.py`: Recomputes the symmetric eigenvalue truncation and requires the submitted symmetric PSD projection to match within `1e-6` relative spectral tolerance.
- `qr_factorization.py`: Checks reduced-QR dimensions, orthonormal columns, upper-triangular `R`, and reconstruction within `1e-6` relative max-element tolerance.
- `randomized_svd.py`: Checks dimensions, nonnegative descending singular values, and orthonormal factors. It accepts a truncated SVD whose reconstruction residual is within `0.05` absolute-plus-relative Frobenius norm of the optimal rank-`k` residual.
- `shortest_path_dijkstra.py`: Reconstructs the CSR graph and recomputes undirected all-pairs shortest paths. It accepts `None` or infinity for unreachable pairs and compares finite values within `1e-6` relative tolerance.
- `spectral_clustering.py`: Requires integer labels for the requested number of nonempty clusters and optional `n_clusters` consistency; it compares against a deterministic scikit-learn spectral clustering reference using adjusted Rand index at least `0.90`, allowing cluster relabeling.
- `tsp.py`: Requires a closed tour starting and ending at city `0`, visiting all other cities once, and computes its distance against an OR-Tools CP-SAT optimum. The distance tolerance is only numerical roundoff.
- `vertex_cover.py`: Requires unique integer vertices covering every edge and compares cover size with the optimum found by OR-Tools CP-SAT through an equivalent maximum independent set.
