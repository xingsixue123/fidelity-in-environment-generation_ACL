# Validator decisions

All validators catch malformed answers and return `False`. Outputs are restricted to built-in containers and scalars or plain NumPy arrays, so lazy or executable wrappers cannot defer computation into validation. Each task's input is the supplied generated problem.

- **capacitated_facility_location:** Cast facility flags to bool, round and clip assignments to 0/1, then check service, capacity, and open facilities. Ignore reported objective except requiring its key; recomputed cost must be at most 1.01 times a fresh HiGHS optimum plus 1e-6.
- **convex_hull:** Require distinct indices and matching hull points (atol 1e-6, rtol 1e-5), counterclockwise orientation, no negative turns, and all input points inside each edge to cross-product tolerance 1e-9. Collinear edge vertices are allowed.
- **eigenvectors_real:** Require descending eigenvalues and row eigenvectors; check residual divided by matrix Frobenius norm and row orthonormality within 1e-6.
- **gzip_compression:** Require bytes that gzip.decompress reproduces exactly; allow any valid gzip headers or members and size no greater than ceil(1.001 times deterministic level-9 gzip size).
- **kd_tree:** Require distinct integer indices, ascending nonnegative squared distances, per-neighbor distance consistency, and the exact top-k squared distances within rtol=atol=1e-4; distance ties may choose any index.
- **kernel_density_estimation:** Recompute sklearn KDE log densities, match finite/non-finite locations, and compare finite values with rtol 1e-4 and atol 1e-6.
- **kmeans:** Require integer labels in [0,k); empty clusters are allowed. Compute within-cluster squared error and require 0.95 times it to be at most a fresh unseeded sklearn KMeans cost plus 1e-5; all-zero labels are the reference fallback.
- **lasso:** Compare only the specified objective, with returned value at most fresh sklearn Lasso's objective plus 1e-5; zero coefficients are the reference fallback.
- **lu_factorization:** Require a near permutation P, lower/upper triangular factors (forbidden entries at most 1e-8), and P L U matching A with rtol=atol=1e-6; factor diagonals are free.
- **matrix_sqrt:** Require a nested-list complex X with X X matching A at rtol 1e-5 and atol 1e-8; NumPy-parsable complex strings are accepted. An empty X is accepted only if scipy sqrtm fails.
- **max_flow_min_cost:** Check capacity, both directions, self-loops, conservation, and source/sink balance to 1e-5; compare flow and cost to NetworkX reference at 1e-5. The supplied reference stores costs as `cost`, which NetworkX's default min-cost routine ignores; the validator matches that actual reference flow while pricing it with the stored costs.
- **minimum_spanning_tree:** Recreate NetworkX's reference MST and require its exact sorted [u,v,weight] list, including tie choices; numeric u/v values compare by value.
- **minimum_volume_ellipsoid:** Require symmetric positive definite X, every point within 1+1e-8, and reported objective matching -log det X at rtol 1e-5, atol 1e-8. Require that objective within 1% of fresh CLARABEL optimum; failed reference rejects.
- **ode_lotkavolterra:** Require finite nonnegative final state of the correct shape, matching a fresh RK45 integration with componentwise error at most 1e-8 + 1e-5 times the reference magnitude.
- **ode_stiff_robertson:** Require finite components at least -1e-10 and mass conservation within 5e-6; compare componentwise against Radau and BDF references using 3e-6/3e-9 or, when they disagree, 1e-5/1e-8 relative/absolute tolerances.
- **pca:** Require orthonormal rows (rtol 1e-4, atol 1e-5) spanning the leading right-singular subspace of centered X (same tolerances on projection matrices); rotations within the subspace are accepted.
- **polynomial_mixed:** Compare position by position to NumPy roots sorted descending by (real, imaginary), using L2 relative error at most 1e-6 and denominator floor 1e-12; NumPy-parsable complex strings are accepted.
- **procrustes:** Require orthogonal G and elementwise agreement with the SVD solution within rtol=atol=1e-5.
- **psd_cone_projection:** Require symmetric X with eigenvalues at least -1e-5 and squared Frobenius projection cost at most (1+1e-5) times the optimum plus 1e-8.
- **qr_factorization:** Require square orthonormal Q, upper trapezoidal R (forbidden entries at most 1e-6), and Q R matching A within absolute 1e-6.
- **randomized_svd:** Require orthonormal U/V columns within 1e-5, finite nonnegative descending S, and relative Frobenius reconstruction error under the owner-specified type/shape/rank formula capped at 0.9.
- **shortest_path_dijkstra:** Recompute undirected Dijkstra distances, require exact unreachable positions (None or infinity), and compare finite values with rtol 1e-5 and atol 1e-8.
- **spectral_clustering:** Build a deterministic normalized-Laplacian embedding and 15-iteration farthest-first Lloyd reference. Require reference agreement or near-reference normalized cut, one structural signal and quality floors; use the specified relaxed thresholds for weak graphs, reject column-window argmax shortcuts, and require stronger agreement plus two signals for near-index shortcuts.
- **tsp:** Require a closed tour from 0 with each city once and positive traversed distances; compare cost to a proven CP-SAT optimum, without a feasibility-only fallback.
- **vertex_cover:** Require every edge covered and list length, including repeats, equal to the SAT-certified minimum; use the all-vertices fallback if SAT fails.
