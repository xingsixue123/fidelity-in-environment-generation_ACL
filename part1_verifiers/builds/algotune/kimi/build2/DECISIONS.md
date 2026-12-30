# Validator decisions

All validators reject malformed shapes, invalid indices, NaNs and unexpected non-finite values, and return `False` on any exception. Extra dictionary keys are ignored; list-like numerical outputs may be Python lists, tuples or NumPy arrays.

- **convex_hull**: Requires the exact strict SciPy hull, in CCW order up to cyclic rotation, with matching vertices and points and no closing duplicate. Coordinates use `rtol=1e-10`, `atol=1e-12`; collinear boundary points are excluded.
- **gzip_compression**: Requires a bytes gzip stream that decompresses exactly to the plaintext and is no longer than deterministic level-9 `mtime=0` output. Alternate valid gzip encodings and members are allowed.
- **shortest_path_dijkstra**: Recomputes all-pairs Dijkstra distances and checks every entry with `rtol=1e-8`, `atol=1e-9`. Unreachable entries may be `None` or positive infinity.
- **max_flow_min_cost**: Checks capacities, non-negativity, conservation and source/sink balance, then compares maximum flow value and cost with NetworkX. Numerical flow tolerance is `1e-7`; equal or better optima are accepted.
- **vertex_cover**: Requires distinct valid vertex indices covering every edge and a cardinality no greater than the exact SAT reference optimum. Output order is irrelevant.
- **eigenvectors_real**: Checks descending eigenvalues against `eigh` (`rtol=1e-6`), row-wise eigenvector residuals and orthonormality. Signs and arbitrary bases within degenerate eigenspaces are accepted.
- **kmeans**: Requires `k` nonempty clusters with labels in `[0,k-1]`; recomputed WCSS must be within `1e-6` relative tolerance of deterministic KMeans or better. Label permutations and better local/global optima are accepted.
- **procrustes**: Checks both orthogonality identities to about `1e-6`, then requires squared Frobenius error no worse than the SVD optimum within `1e-7` scaled tolerance.
- **randomized_svd**: Checks shapes, orthonormal thin factors, nonnegative singular values and reconstruction error no worse than seeded randomized SVD plus `1e-5 ||A||`. Signs, component order and better approximations are accepted.
- **ode_lotkavolterra**: Reintegrates with RK45 at reference accuracy and compares the final two states using `rtol=1e-6`, `atol=1e-8`; final populations must be strictly positive and finite.
- **lu_factorization**: Checks a true permutation matrix, unit lower-triangular L, upper-triangular U, and `A=PLU` with scale-aware `1e-7` relative tolerance. Any valid pivoting is accepted.
- **capacitated_facility_location**: Requires binary status/assignments, unique service, open-facility and capacity feasibility, a consistent reported objective, and HIGHS-optimal cost within `1e-6` scaled tolerance.
- **matrix_sqrt**: Checks `X@X=A` (`rtol=1e-6`), nonnegative eigenvalue real parts, and agreement with SciPy's principal root (`rtol=1e-5`) to exclude alternate square roots.
- **minimum_volume_ellipsoid**: Requires symmetric positive-definite X, containment within `2e-6`, a reported `-logdet(X)` consistent within `1e-5`, and objective within `2e-5` scaled tolerance of CLARABEL or better.
- **tsp**: Requires a directed Hamiltonian tour starting and ending at 0 and compares its exact matrix cost with CP-SAT's proven optimum. Reverse/alternate tours are accepted when equally optimal.
- **lasso**: Recomputes `(1/(2n))||y-Xw||^2 + 0.1||w||_1`; candidate objective must be within `1e-6` scaled tolerance of sklearn's no-intercept solution or better.
- **kernel_density_estimation**: Recomputes sklearn KDE log densities and compares finite entries with `rtol=1e-7`, `atol=1e-9`. Expected negative-infinite densities must also be negative infinity.
- **psd_cone_projection**: Checks symmetry and PSD feasibility, then agreement with the unique eigenvalue-clipped projection using `rtol=1e-6` and scale-aware absolute tolerance.
- **qr_factorization**: Requires reduced shapes, orthonormal Q columns, upper-triangular R and `A=QR` at `1e-7` relative tolerance. Column sign changes and rank-deficient valid factorizations are accepted.
- **pca**: Requires row-orthonormal components and centered projected variance within `1e-6` relative tolerance of sklearn's optimum or better. Signs and rotations within tied principal subspaces are accepted.
- **spectral_clustering**: Since generated problems omit ground-truth labels, compares with seeded spectral clustering using label-invariant ARI and NMI, both at least `0.9`; requires all `k` labels. The optional `n_clusters` field must match.
- **polynomial_mixed**: Recomputes and reference-sorts roots, enforces descending `(real,imag)` order, and compares elementwise using the stated `rtol=1e-6` plus `atol=1e-9` near zero.
- **ode_stiff_robertson**: Reintegrates with Radau at reference accuracy and compares final states using `rtol=1e-6`, `atol=1e-8` (needed for the trace second species); non-finite or materially negative states are rejected.
- **minimum_spanning_tree**: Checks original edges/weights, lexicographic `(u,v)` order, acyclicity, original connectivity and minimum total weight. Disconnected generated graphs are interpreted as minimum spanning forests, matching NetworkX.
- **kd_tree**: A SciPy KD-tree checks distinct, sorted true nearest neighbors with ties allowed and validates reported distances. Both description-compliant Euclidean distances and the reference's squared-L2 distances are accepted, consistently for the whole matrix, with float32 allowance.
