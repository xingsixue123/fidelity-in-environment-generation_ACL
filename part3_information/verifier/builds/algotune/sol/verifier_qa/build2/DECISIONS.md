# Validator decisions

- **capacitated_facility_location:** Require status and assignment shapes, one rounded binary assignment per customer, open facilities and capacities. Recompute cost; require at most 1.01 times a successful HiGHS MIP optimum plus 1e-6. `objective_value` is required but ignored.
- **convex_hull:** Require distinct integral vertex indices, matching points (rtol 1e-5, atol 1e-6), counterclockwise nonnegative turns, and all input points inside each edge with cross product at least -1e-9. Collinear edge points are accepted.
- **eigenvectors_real:** Require descending eigenvalues and row oriented list eigenvectors. Check orthonormality, residual relative to the Frobenius norm (with a 1e-12 zero guard), and eigenvalues within 1e-6.
- **gzip_compression:** Require bytes whose gzip decompression exactly recovers plaintext; allow any gzip header and members with length at most ceil(1.001 times level 9, mtime 0 length).
- **kd_tree:** Require distinct integer indices and exact nearest neighbors per query, allowing ties; squared distances, order, and recomputed values use rtol and atol 1e-4. Boundary queries are required when present in the reference output.
- **kernel_density_estimation:** Compare sklearn log densities at rtol 1e-4, atol 1e-6; finite positions must match exactly and all other positions must be nonfinite.
- **kmeans:** Require integer labels in [0,k), allowing unused labels. Compare within cluster sum of squares to a fresh unseeded sklearn run via 0.95 times answer cost <= reference cost + 1e-5; fallback is all zero labels.
- **lasso:** Compare the stated alpha 0.1 objective to a fresh sklearn Lasso fit within 1e-5 absolute. Fallback is the zero vector.
- **lu_factorization:** Require binary permutation matrix to 1e-8, triangular zeros to 1e-8, and P L U close to A with rtol and atol 1e-6. Diagonals are unrestricted.
- **matrix_sqrt:** Require a nested list complex matrix with X X close to A at rtol 1e-5, atol 1e-8. Empty X is accepted only when scipy sqrtm raises.
- **max_flow_min_cost:** Require capacity, nonnegative flow, conservation and source/sink balance within 1e-5; flow value must attain the NetworkX maximum and cost the minimum at 1e-5 absolute. The reference task's `cost` edge attribute is supplied as NetworkX `weight` when computing the optimum.
- **minimum_spanning_tree:** Require the exact NetworkX reference list, with u < v, sorted by (u,v), including its tie choice and weights.
- **minimum_volume_ellipsoid:** Require symmetric X within rtol 1e-5, atol 1e-8, eigenvalues >= -1e-8, every point within 1+1e-8, and reported objective equal to -log det X at rtol 1e-5. Compare that objective to a successful CLARABEL optimum within 1%.
- **ode_lotkavolterra:** Compare nonnegative finite final state to a fresh RK45 integration with rtol=atol=1e-10; answer tolerance is 1e-8 + 1e-5 times reference magnitude per component.
- **ode_stiff_robertson:** Require nonnegative components within -1e-10 and mass conservation within 5e-6. Compare to fresh Radau and BDF states using 3e-6 relative and 3e-9 absolute when references agree, otherwise 1e-5 and 1e-8.
- **pca:** Require row orthonormality within rtol 1e-4, atol 1e-5 and each row aligned up to sign with the corresponding centered SVD component at the same tolerance.
- **polynomial_mixed:** Compare finite complex roots positionwise to single thread np.roots sorted descending by (real, imaginary), using norm relative error <= 1e-6.
- **procrustes:** Require an orthogonal G within 1e-5 and compare to the SVD reference G with rtol and atol 1e-5.
- **psd_cone_projection:** Require symmetry, eigenvalues >= -1e-5, and Frobenius projection objective at most 1+1e-5 times optimum plus a 1e-12 roundoff allowance.
- **qr_factorization:** Require Q orthonormal and Q R = A within absolute 1e-6; below diagonal R entries must be within 1e-6.
- **randomized_svd:** Require finite orthonormal U and V to 1e-5, nonnegative descending S, and reconstruction error below the matrix type and dimension dependent capped 0.9 threshold specified by the owner.
- **shortest_path_dijkstra:** Compare all finite distances to scipy undirected Dijkstra at rtol 1e-5, atol 1e-8; unreachable pairs are infinite or None. Empty answer is accepted only if the scipy reference fails.
- **spectral_clustering:** Require exactly min(n,k) nonnegative integral labels and reject contiguous column argmax patterns. Compare to a deterministic normalized similarity eigenvector and Lloyd reference with ARI/NMI and Ncut limits, structural signals, and weak graph relaxations specified by the owner; near index patterns need full reference agreement and two signals.
- **tsp:** Require integer 0 rooted closed Hamiltonian tour with positive traversed distances; cost must equal a CP-SAT proven optimum.
- **vertex_cover:** Require an edge covering list of in range integral nodes and length equal to the SAT minimum, counting duplicates. If SAT fails, compare with the all vertices fallback.

All validators return False for malformed output and reference failures except the explicit fallbacks above. Ordinary containers and NumPy arrays are accepted; lazy wrappers and arbitrary custom array objects are not intentionally supported.
