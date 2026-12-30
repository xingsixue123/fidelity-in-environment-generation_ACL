# Validator decisions

- General: validators accept plain nested lists/scalars and plain NumPy arrays where the task description allows them; ndarray subclasses, generators, and lazy wrappers are rejected. All exceptions return False. References are recomputed from the submitted problem, and reference failures reject unless specifically noted.

## Numerical and matrix tasks
- `capacitated_facility_location`: casts facility status to bool from booleans or finite numbers, rounds assignments and requires binary feasibility, then recomputes cost and compares with a fresh HiGHS MIP within `1e-6`; reported `objective_value` is ignored.
- `eigenvectors_real`: requires a two-item tuple, descending eigenvalues, row eigenvectors with orthonormality `1e-6`, and residual/Frobenius norm `1e-6`.
- `lu_factorization`: verifies a 0/1 permutation within `1e-8`, off-triangular entries within `1e-8`, and `P L U = A` with `rtol=atol=1e-6`; unit diagonal is not required.
- `matrix_sqrt`: requires nested-list `X` and `X X ≈ A` with `rtol=1e-5`, `atol=1e-8`; an empty `X` is accepted only when SciPy's reference fails. Complex strings are converted by NumPy.
- `pca`: checks plain component shape, orthonormal rows `1e-4`, and alignment of the returned subspace to the exact leading centered-SVD subspace within `1e-4` plus `1e-5`; rotations within a degenerate subspace are valid.
- `polynomial_mixed`: computes `np.roots` with single-threaded BLAS, sorts descending by real then imaginary part, and requires finite roots, same length, and norm-wise relative error `1e-6`.
- `procrustes`: verifies orthogonality `1e-5` and compares to the SVD Procrustes solution with `rtol=atol=1e-5`.
- `psd_cone_projection`: checks symmetry, eigenvalues >= `-1e-5`, and squared Frobenius objective within a relative `1e-5` of the spectral reference.
- `qr_factorization`: checks orthonormal Q columns and `Q R = A` with `rtol=atol=1e-6`; the lower triangle of R's leading block must be zero within `1e-6`, while diagonals are unconstrained.
- `randomized_svd`: rejects non-plain U/S/V, checks shapes, finite values, non-increasing S, orthonormality `1e-5`, and the task-specific reconstruction-error cap (maximum `0.9`).

## Statistics and ODEs
- `kernel_density_estimation`: recomputes sklearn KernelDensity, requires finite/-inf positions to match exactly and finite values within `1e-6 + 1e-4 |ref|`.
- `kmeans`: accepts plain integer-label lists/tuples/arrays only in `[0,k)` (not all clusters must be used), computes exact within-cluster SSE, and accepts up to a fresh default-sklearn reference plus 5.3% (`(ref+1e-5)/0.95`).
- `lasso`: accepts only a coefficient vector of correct length and compares objective, not coefficients, with `alpha=0.1`; it allows `reference objective + 1e-5`.
- `ode_lotkavolterra`: recomputes RK45 with `rtol=atol=1e-10` and requires finite, non-negative final state within `1e-8 + 1e-5 |ref|`; reference failure rejects.
- `ode_stiff_robertson`: recomputes Radau (`1e-11`, `1e-9`) and BDF (`5e-10`, `1e-9`), uses `rtol=3e-6`, `atol=3e-9` when references agree, otherwise `1e-5`, `1e-8`; also requires nonnegativity >= `-1e-10` and mass conservation `5e-6`.

## Graphs, geometry and discrete tasks
- `convex_hull`: requires distinct CCW vertices, consistent `hull_points` within `rtol=1e-5`, `atol=1e-6`, no clockwise/reflex turn, and containment with outside tolerance `-1e-9`. Integral-float vertex indices are accepted, and collinear zero-cross products are accepted.
- `gzip_compression`: accepts bytes (including bytes subclasses, not bytearray/memoryview) only if `gzip.decompress` exactly restores plaintext and length is <= ceil(1.001 * plaintext length). Multi-member gzip streams and arbitrary gzip headers are accepted; zlib/raw deflate is rejected.
- `kd_tree`: requires exact top-k squared Euclidean neighbors, sorted distances, no duplicate indices, ties accepted, and tolerances `rtol=atol=1e-4`; plain Euclidean distances are rejected.
- `max_flow_min_cost`: permits real-valued flows with `1e-5` feasibility tolerances, skips source/sink in conservation, and requires max-flow and min-cost bounds relative to a fresh NetworkX reference. The generated reference output itself can fail this if it ignores the task's cost field.
- `minimum_spanning_tree`: requires the exact reference edge list, including u < v, `(u,v)` ordering, ties and weights within `1e-6`.
- `shortest_path_dijkstra`: rebuilds the CSR graph, recomputes undirected Dijkstra, requires finite distances within `1e-8 + 1e-5 |ref|`, `None` for unreachable entries, and accepts an empty answer only if the reference also fails.
- `spectral_clustering`: uses a deterministic normalized-Laplacian spectral reference (top-k eigenvectors, row normalization, farthest-first init, 15 Lloyd iterations), accepts agreement ARI/NMI >= 0.65 or Ncut slack <= 0.10, requires structural signal and floors, relaxes on weak-signal graphs, and rejects obvious eigenvector-argmax shortcut labels.
- `tsp`: requires integers `[0,n-1]`, start/end city 0, every other city once, positive traversed distances, and cost no greater than a fresh CP-SAT optimum.
- `vertex_cover`: does not de-duplicate, accepts integral-float nodes, requires a full cover and length equal to an exact SAT binary-search minimum. Plain NumPy integer arrays are also accepted.
